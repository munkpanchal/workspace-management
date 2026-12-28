import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.set_superadmin import set_superadmin
from tests.conftest import (
    MIGRATOR_URL,
    Account,
    TenantSession,
    bearer,
    signup,
    unique_email,
)

P = "/api/v1/platform/organizations"
PW = "Secret1"


async def _superadmin(c: httpx.AsyncClient, email: str | None = None) -> dict[str, str]:
    email = email or unique_email("super")
    engine = create_async_engine(MIGRATOR_URL)
    try:
        async with engine.begin() as conn:
            await set_superadmin(conn, email, PW)
    finally:
        await engine.dispose()
    r = await c.post("/api/v1/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200, r.text
    return bearer(r.json()["access_token"])


async def _org_name(c: httpx.AsyncClient, a: Account) -> str:
    me = (await c.get("/api/v1/me", headers=a.headers)).json()
    return str(me["memberships"][0]["org_name"])


async def test_owner_cannot_reach_platform_routes(client: httpx.AsyncClient) -> None:
    a = await signup(client)
    assert (await client.get(P, headers=a.headers)).status_code == 404
    r = await client.post(f"{P}/{a.org_id}/suspend", headers=a.headers)
    assert r.status_code == 404
    assert (await client.get("/api/v1/me", headers=a.headers)).json()["is_superadmin"] is False


async def test_superadmin_lists_every_org_but_reads_no_tenant_data(
    client: httpx.AsyncClient,
) -> None:
    a, b = await signup(client), await signup(client)
    admin = await _superadmin(client)
    for acct in (a, b):
        r = await client.get(P, headers=admin, params={"q": await _org_name(client, acct)})
        (item,) = r.json()["items"]
        assert item["id"] == str(acct.org_id)
        assert item["owner_emails"] == [acct.email]
        assert item["member_count"] == 1
    assert (await client.get(f"/api/v1/orgs/{a.org_id}/clients", headers=admin)).status_code == 404


async def test_suspension_blocks_only_that_org_and_is_audited(
    client: httpx.AsyncClient,
) -> None:
    a, b = await signup(client), await signup(client)
    admin = await _superadmin(client)
    url = f"/api/v1/orgs/{a.org_id}/clients"

    for _ in range(2):  # idempotent
        assert (await client.post(f"{P}/{a.org_id}/suspend", headers=admin)).status_code == 204
    blocked = await client.get(url, headers=a.headers)
    assert blocked.status_code == 403
    assert blocked.json()["error"]["code"] == "org_suspended"
    me = (await client.get("/api/v1/me", headers=a.headers)).json()
    assert me["memberships"][0]["org_suspended"] is True
    other = await client.get(f"/api/v1/orgs/{b.org_id}/clients", headers=b.headers)
    assert other.status_code == 200

    assert (await client.post(f"{P}/{a.org_id}/reactivate", headers=admin)).status_code == 204
    assert (await client.get(url, headers=a.headers)).status_code == 200
    log = await client.get(
        f"/api/v1/orgs/{a.org_id}/audit-log?entity_type=organization", headers=a.headers
    )
    assert [e["changes"]["suspended"]["new"] for e in log.json()["items"]] == [False, True]


async def test_there_is_only_one_superadmin(client: httpx.AsyncClient) -> None:
    first = await _superadmin(client)
    second = await _superadmin(client)
    assert (await client.get(P, headers=first)).status_code == 404
    assert (await client.get(P, headers=second)).status_code == 200


@pytest.mark.parametrize(
    "statement",
    [
        "INSERT INTO platform_admin (user_id) VALUES (:user)",
        "INSERT INTO org_suspensions (org_id, suspended_by) VALUES (:org, :user)",
        "SELECT platform_set_org_suspended(:org, true, NULL)",
    ],
)
async def test_runtime_role_cannot_escalate(
    client: httpx.AsyncClient, tenant_session: TenantSession, statement: str
) -> None:
    a = await signup(client)
    async with tenant_session(org_id=a.org_id, user_id=a.user_id) as s:
        with pytest.raises(DBAPIError):
            await s.execute(text(statement), {"org": a.org_id, "user": a.user_id})
