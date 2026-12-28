"""Tests run against real PostgreSQL as app_runtime, so RLS is active.

Needed environment (see .env.example): POSTGRES_SUPERUSER_PASSWORD, MIGRATOR_PASSWORD,
RUNTIME_PASSWORD, and optionally POSTGRES_HOST/POSTGRES_PORT/REDIS_URL.
A throwaway database `agency_test` is rebuilt once per test session.
"""

import asyncio
import os
import subprocess
import sys
import tempfile
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path

import asyncpg
import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

HOST = os.environ.get("POSTGRES_HOST", "127.0.0.1")
PORT = os.environ.get("POSTGRES_PORT", "5432")
SUPER_USER = os.environ.get("POSTGRES_SUPERUSER", "postgres")
# Generated files never land in the working tree.
os.environ["STORAGE_LOCAL_DIR"] = tempfile.mkdtemp(prefix="agency-test-storage-")
os.environ.setdefault("JWT_SECRET", "test-secret-test-secret-test-secret-0123")
SUPER_PW = os.environ.get("POSTGRES_SUPERUSER_PASSWORD", "")
MIGRATOR_PW = os.environ.get("MIGRATOR_PASSWORD", "")
RUNTIME_PW = os.environ.get("RUNTIME_PASSWORD", "")
TEST_DB = "agency_test"
REDIS_TEST_URL = os.environ.get(
    "TEST_REDIS_URL", f"redis://127.0.0.1:{os.environ.get('REDIS_PORT', '6379')}/15"
)

RUNTIME_URL = f"postgresql+asyncpg://app_runtime:{RUNTIME_PW}@{HOST}:{PORT}/{TEST_DB}"
MIGRATOR_URL = f"postgresql+asyncpg://app_migrator:{MIGRATOR_PW}@{HOST}:{PORT}/{TEST_DB}"

os.environ["DATABASE_URL"] = RUNTIME_URL if RUNTIME_PW else "postgresql+asyncpg://u:p@localhost/x"
os.environ["REDIS_URL"] = REDIS_TEST_URL
os.environ.setdefault("JWT_SECRET", "test-secret-test-secret-test-secret-0123")

from app.core.config import Settings, get_settings  # noqa: E402
from app.main import create_app  # noqa: E402

PASSWORD = "correct-horse-battery"
ORIGIN = "https://test"
CSRF_HEADERS = {"Origin": ORIGIN, "X-Requested-With": "fetch"}


async def _bootstrap_database() -> None:
    # Mirrors infra/postgres/01-roles.sh. Keep the two in step.
    admin = await asyncpg.connect(
        host=HOST, port=int(PORT), user=SUPER_USER, password=SUPER_PW, database="postgres"
    )
    try:
        for role, pw in (("app_migrator", MIGRATOR_PW), ("app_runtime", RUNTIME_PW)):
            literal = await admin.fetchval("SELECT quote_literal($1::text)", pw)
            verb = (
                "ALTER"
                if await admin.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", role)
                else "CREATE"
            )
            await admin.execute(
                f"{verb} ROLE {role} LOGIN PASSWORD {literal} NOSUPERUSER NOBYPASSRLS"
            )
        await admin.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
        await admin.execute(f"CREATE DATABASE {TEST_DB} OWNER app_migrator")
    finally:
        await admin.close()
    db = await asyncpg.connect(
        host=HOST, port=int(PORT), user=SUPER_USER, password=SUPER_PW, database=TEST_DB
    )
    try:
        await db.execute(
            """
            CREATE EXTENSION IF NOT EXISTS citext;
            ALTER SCHEMA public OWNER TO app_migrator;
            REVOKE ALL ON SCHEMA public FROM PUBLIC;
            GRANT USAGE ON SCHEMA public TO app_runtime;
            ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA public
              GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_runtime;
            ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA public
              GRANT USAGE, SELECT ON SEQUENCES TO app_runtime;
            """
        )
    finally:
        await db.close()


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    if not (SUPER_PW and MIGRATOR_PW and RUNTIME_PW):
        pytest.fail(
            "database env not set: need POSTGRES_SUPERUSER_PASSWORD, MIGRATOR_PASSWORD and "
            "RUNTIME_PASSWORD (a skip here would hide every RLS test)",
            pytrace=False,
        )
    asyncio.run(_bootstrap_database())
    subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=Path(__file__).resolve().parent.parent,
        env={**os.environ, "MIGRATOR_DATABASE_URL": MIGRATOR_URL},
        check=True,
    )


@pytest.fixture
def settings() -> Settings:
    return Settings(
        jwt_secret="test-secret-test-secret-test-secret-0123",
        allowed_origins=ORIGIN,
        # Generous so unrelated tests never trip limits; rate limit tests override.
        rl_login_ip=(100000, 60),
        rl_login_email=(100000, 60),
        rl_signup_ip=(100000, 60),
        rl_signup_email=(100000, 60),
        rl_refresh_ip=(100000, 60),
        rl_accept_ip=(100000, 60),
        rl_invite_user=(100000, 60),
        rl_export_user=(100000, 60),
        rl_send_user=(100000, 60),
        rl_pdf_user=(100000, 60),
    )


@pytest_asyncio.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(RUNTIME_URL)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def app(settings: Settings, engine: AsyncEngine) -> AsyncIterator[FastAPI]:
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: settings
    application.state.engine = engine
    application.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    redis = Redis.from_url(REDIS_TEST_URL)
    await redis.flushdb()
    application.state.redis = redis
    yield application
    await redis.aclose()


def make_client(app: FastAPI, ip: str = "10.0.0.1") -> httpx.AsyncClient:
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=(ip, 1234)), base_url=ORIGIN
    )


@pytest_asyncio.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with make_client(app) as c:
        yield c


def unique_email(prefix: str = "u") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.com"


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class Account:
    def __init__(self, email: str, token: str, user_id: uuid.UUID, org_id: uuid.UUID) -> None:
        self.email = email
        self.token = token
        self.user_id = user_id
        self.org_id = org_id

    @property
    def headers(self) -> dict[str, str]:
        return bearer(self.token)


async def signup(client: httpx.AsyncClient, email: str | None = None) -> Account:
    email = email or unique_email("owner")
    r = await client.post(
        "/api/v1/auth/signup",
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": "Owner Person",
            "org_name": f"Org {uuid.uuid4().hex[:6]}",
        },
    )
    assert r.status_code == 201, r.text
    token = r.json()["access_token"]
    me = (await client.get("/api/v1/me", headers=bearer(token))).json()
    return Account(
        email, token, uuid.UUID(me["user"]["id"]), uuid.UUID(me["memberships"][0]["org_id"])
    )


async def add_member(
    client: httpx.AsyncClient, owner: Account, role: str, email: str | None = None
) -> Account:
    """Invite and accept through the real API so tests exercise the same path as users."""
    email = email or unique_email(role)
    inv = await client.post(
        f"/api/v1/orgs/{owner.org_id}/invitations",
        headers=owner.headers,
        json={"email": email, "role": role},
    )
    assert inv.status_code == 201, inv.text
    r = await client.post(
        "/api/v1/auth/accept-invite",
        json={"token": inv.json()["token"], "password": PASSWORD, "full_name": f"{role} person"},
    )
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    me = (await client.get("/api/v1/me", headers=bearer(token))).json()
    return Account(email, token, uuid.UUID(me["user"]["id"]), owner.org_id)


TenantSession = Callable[..., AbstractAsyncContextManager[AsyncSession]]


@pytest.fixture
def tenant_session(engine: AsyncEngine) -> TenantSession:
    """Open a runtime-role transaction with the given tenant settings (or none)."""

    @asynccontextmanager
    async def _open(
        org_id: uuid.UUID | None = None, user_id: uuid.UUID | None = None
    ) -> AsyncIterator[AsyncSession]:
        async with AsyncSession(engine) as s, s.begin():
            if org_id is not None:
                await s.execute(
                    text("SELECT set_config('app.current_org', :v, true)"), {"v": str(org_id)}
                )
            if user_id is not None:
                await s.execute(
                    text("SELECT set_config('app.current_user', :v, true)"), {"v": str(user_id)}
                )
            yield s

    return _open


@pytest.fixture(autouse=True)
def jobs(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[tuple[object, ...]]]:
    """Capture background jobs instead of sending them to the broker.

    Tests that need the effect call the task function directly (see test_invoice_pdf).
    """
    calls: dict[str, list[tuple[object, ...]]] = {"render": [], "send": []}

    async def render(*a: object) -> None:
        calls["render"].append(a)

    async def send(*a: object) -> None:
        calls["send"].append(a)

    monkeypatch.setattr("app.services.invoices.enqueue_render", render)
    monkeypatch.setattr("app.services.invoices.enqueue_send", send)
    return calls
