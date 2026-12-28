"""TASK_BACKEND=inline and the cron endpoints, used where there is no worker or beat."""

import smtplib
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import Settings, asyncpg_url, get_settings
from app.core.errors import AppError
from app.db.session import make_engine, require_rls_bound_role
from app.tasks.dispatch import enqueue_render, enqueue_send
from tests.conftest import MIGRATOR_URL, Account, TenantSession, signup
from tests.invoicing import issue, new_invoice, ready_org

CRON_PATHS = ["/api/v1/cron/bill-retainers", "/api/v1/cron/purge-idempotency-keys"]
SECRET = "cron-secret-cron-secret"


@pytest.fixture
def inline(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("TASK_BACKEND", "inline")
    monkeypatch.setenv("SMTP_HOST", "localhost")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


async def _issued(c: httpx.AsyncClient) -> tuple[Account, dict[str, Any]]:
    who = await signup(c)
    await ready_org(c, who)
    inv = await new_invoice(c, who)
    return who, (await issue(c, who, inv["id"])).json()


async def _pdf_key(tenant_session: TenantSession, who: Account, invoice_id: str) -> str | None:
    async with tenant_session(org_id=who.org_id) as s:
        key: str | None = (
            await s.execute(text("SELECT pdf_key FROM invoices WHERE id = :i"), {"i": invoice_id})
        ).scalar_one()
    return key


async def test_inline_render_stores_the_pdf(
    client: httpx.AsyncClient, tenant_session: TenantSession, inline: None
) -> None:
    who, inv = await _issued(client)
    await enqueue_render(who.org_id, inv["id"])
    assert await _pdf_key(tenant_session, who, inv["id"]) is not None


async def test_inline_send_works_when_no_pdf_is_stored_yet(
    client: httpx.AsyncClient,
    tenant_session: TenantSession,
    inline: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: list[tuple[Any, ...]] = []
    monkeypatch.setattr("app.services.invoice_delivery.send_mail", lambda *a: sent.append(a))
    who, inv = await _issued(client)
    await enqueue_send(who.org_id, inv["id"], ["a@b.example"], None)
    to, subject, _, attachment = sent[0]
    assert to == ["a@b.example"] and inv["number"] in subject
    assert attachment[1].startswith(b"%PDF")


async def test_inline_send_failure_reaches_the_caller(
    client: httpx.AsyncClient, inline: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(*_: object) -> None:
        raise smtplib.SMTPException("refused")

    monkeypatch.setattr("app.services.invoice_delivery.send_mail", refuse)
    who, inv = await _issued(client)
    with pytest.raises(AppError) as err:
        await enqueue_send(who.org_id, inv["id"], ["a@b.example"], None)
    assert err.value.status == 502


async def test_transaction_pooler_engine_keeps_no_prepared_statements(settings: Settings) -> None:
    settings.db_transaction_pooler = True
    settings.database_url = get_settings().database_url
    engine = make_engine(settings)
    try:
        for value in (1, 2):
            async with engine.begin() as conn:
                got = await conn.execute(text("SELECT CAST(:v AS int)"), {"v": value})
                assert got.scalar_one() == value
                left = await conn.execute(text("SELECT count(*) FROM pg_prepared_statements"))
                assert left.scalar_one() <= 1  # only the one running now
    finally:
        await engine.dispose()


def test_console_database_urls_are_accepted() -> None:
    given = "postgresql://u:p%40ss@host/db?sslmode=verify-full&channel_binding=require"
    assert asyncpg_url(given) == "postgresql+asyncpg://u:p%40ss@host/db?ssl=verify-full"
    plain = "postgresql+asyncpg://u:p@localhost:5432/db"
    assert asyncpg_url(plain) == plain


def test_app_database_url_wins_over_the_integration_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://owner:x@host/db")
    monkeypatch.setenv("APP_DATABASE_URL", "postgresql://app_runtime:x@host/db")
    assert "app_runtime" in str(Settings().database_url)
    monkeypatch.delenv("APP_DATABASE_URL")
    assert "owner" in str(Settings().database_url)


async def test_only_a_role_bound_by_rls_is_accepted(engine: AsyncEngine) -> None:
    await require_rls_bound_role(engine)  # app_runtime
    owner = create_async_engine(MIGRATOR_URL)
    try:
        with pytest.raises(RuntimeError, match="row level security"):
            await require_rls_bound_role(owner)
    finally:
        await owner.dispose()


@pytest.mark.parametrize("path", CRON_PATHS)
async def test_cron_is_off_without_a_secret(client: httpx.AsyncClient, path: str) -> None:
    r = await client.get(path, headers={"Authorization": f"Bearer {SECRET}"})
    assert r.status_code == 404


@pytest.mark.parametrize("path", CRON_PATHS)
async def test_cron_requires_the_secret(
    client: httpx.AsyncClient, settings: Settings, path: str
) -> None:
    settings.cron_secret = SecretStr(SECRET)
    assert (await client.get(path)).status_code == 401
    wrong = await client.get(path, headers={"Authorization": "Bearer nope"})
    assert wrong.status_code == 401
    ok = await client.get(path, headers={"Authorization": f"Bearer {SECRET}"})
    assert ok.status_code == 200
