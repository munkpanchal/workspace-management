import httpx
import pytest
from fastapi import FastAPI
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings, get_settings
from app.main import create_app
from app.tasks.maintenance import purge_idempotency_keys
from tests.books import build_books
from tests.conftest import (
    Account,
    TenantSession,
    make_client,
    signup,
)
from tests.invoicing import base

SECRET = "test-secret-test-secret-test-secret-0123"


def _prod(**over: object) -> Settings:
    values: dict[str, object] = {
        "env": "production",
        "jwt_secret": SECRET,
        "allowed_origins": "https://app.example.com",
        **over,
    }
    return Settings(**values)  # type: ignore[arg-type]


def test_production_accepts_a_proper_configuration() -> None:
    assert _prod().env == "production"


@pytest.mark.parametrize(
    "over",
    [
        {"cookie_secure": False},
        {"jwt_secret": "CHANGE_ME_AT_LEAST_32_CHARACTERS_LONG"},
        {"allowed_origins": "http://app.example.com"},
        {"allowed_origins": "https://app.example.com,http://localhost:5173"},
        {"allowed_origins": ""},
    ],
)
def test_production_refuses_development_shortcuts(over: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        _prod(**over)


def test_development_keeps_its_defaults() -> None:
    assert Settings(jwt_secret=SECRET).cookie_secure is True  # secure by default everywhere


async def test_docs_and_schema_are_not_served_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.main.get_settings", lambda: _prod())
    prod = create_app()
    async with make_client(prod) as c:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert (await c.get(path)).status_code == 404, path


async def test_docs_are_served_outside_production(client: httpx.AsyncClient) -> None:
    assert (await client.get("/openapi.json")).status_code == 200


async def test_api_json_is_never_cacheable_and_keeps_its_own_overrides(
    client: httpx.AsyncClient,
) -> None:
    who = await signup(client)
    me = await client.get("/api/v1/me", headers=who.headers)
    assert me.headers["cache-control"] == "no-store"
    assert me.headers["x-content-type-options"] == "nosniff"
    await build_books(client, who)
    csv = await client.get(f"{base(who)}/exports/clients.csv", headers=who.headers)
    assert csv.headers["cache-control"] == "no-store"
    assert csv.headers.get_list("cache-control") == ["no-store"]  # not added twice


async def test_exports_sends_and_pdf_links_are_rate_limited_per_user(
    app: FastAPI, settings: Settings, client: httpx.AsyncClient
) -> None:
    tight = settings.model_copy(
        update={"rl_export_user": (2, 60), "rl_pdf_user": (2, 60), "rl_send_user": (1, 60)}
    )
    app.dependency_overrides[get_settings] = lambda: tight
    who = await signup(client)
    books = await build_books(client, who)
    other = await signup(client)

    url = f"{base(who)}/exports/clients.csv"
    assert [(await client.get(url, headers=who.headers)).status_code for _ in range(3)] == [
        200,
        200,
        429,
    ]
    limited = await client.get(url, headers=who.headers)
    assert limited.headers["retry-after"].isdigit()
    # Another user, and another export, are not affected by this user's counter.
    assert (
        await client.get(f"{base(other)}/exports/clients.csv", headers=other.headers)
    ).status_code == 200

    pdf = f"{base(who)}/invoices/{books.inv1}/pdf"
    codes = [(await client.get(pdf, headers=who.headers)).status_code for _ in range(3)]
    assert codes[-1] == 429

    send = f"{base(who)}/invoices/{books.inv1}/send"
    body = {"to": ["billing@example.com"]}
    first = await client.post(send, headers=who.headers, json=body)
    second = await client.post(send, headers=who.headers, json=body)
    assert first.status_code != 429 and second.status_code == 429


async def _put_key(session_factory: TenantSession, who: Account, key: str, age_days: int) -> None:
    async with session_factory(org_id=who.org_id) as s:
        await s.execute(
            text(
                "INSERT INTO idempotency_keys (org_id, key, request_hash, created_at) "
                "VALUES (:o, :k, 'h', now() - make_interval(days => :d))"
            ),
            {"o": who.org_id, "k": key, "d": age_days},
        )


async def _keys(session_factory: TenantSession, who: Account) -> set[str]:
    async with session_factory(org_id=who.org_id) as s:
        rows = await s.execute(text("SELECT key FROM idempotency_keys"))
        return {r[0] for r in rows}


async def test_the_purge_removes_only_expired_keys_in_every_organization(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    a, b = await signup(client), await signup(client)
    for who, tag in ((a, "a"), (b, "b")):
        await _put_key(tenant_session, who, f"old-key-{tag}-0001", 8)
        await _put_key(tenant_session, who, f"new-key-{tag}-0001", 1)
    assert await purge_idempotency_keys() >= 2
    assert await _keys(tenant_session, a) == {"new-key-a-0001"}
    assert await _keys(tenant_session, b) == {"new-key-b-0001"}


async def test_the_purge_policy_does_not_let_a_tenant_delete_live_keys_of_another(
    client: httpx.AsyncClient, tenant_session: TenantSession, engine: AsyncEngine
) -> None:
    a, b = await signup(client), await signup(client)
    await _put_key(tenant_session, b, "live-key-b-0001", 1)
    async with tenant_session(org_id=a.org_id) as s:
        result = await s.execute(
            text("DELETE FROM idempotency_keys WHERE org_id = :o"), {"o": b.org_id}
        )
        assert result.rowcount == 0  # type: ignore[attr-defined]
    assert await _keys(tenant_session, b) == {"live-key-b-0001"}
