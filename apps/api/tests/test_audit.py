import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from tests.conftest import TenantSession, add_member, signup


async def test_runtime_role_can_insert_and_read_but_never_change_the_log(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    o = await signup(client)  # signup writes a membership "create" entry
    async with tenant_session(org_id=o.org_id) as s:
        assert (await s.execute(text("SELECT count(*) FROM audit_log"))).scalar_one() >= 1
    for statement in (
        "UPDATE audit_log SET action = 'delete'",
        "DELETE FROM audit_log",
        "TRUNCATE audit_log",
    ):
        with pytest.raises(DBAPIError, match="permission denied"):
            async with tenant_session(org_id=o.org_id) as s:
                await s.execute(text(statement))


async def test_membership_changes_are_audited(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    o = await signup(client)
    viewer = await add_member(client, o, "viewer")
    members = (await client.get(f"/api/v1/orgs/{o.org_id}/members", headers=o.headers)).json()[
        "items"
    ]
    mid = next(m["id"] for m in members if m["user_id"] == str(viewer.user_id))
    await client.patch(
        f"/api/v1/orgs/{o.org_id}/members/{mid}", headers=o.headers, json={"role": "finance"}
    )
    await client.patch(
        f"/api/v1/orgs/{o.org_id}/members/{mid}", headers=o.headers, json={"role": "finance"}
    )  # no-op
    async with tenant_session(org_id=o.org_id) as s:
        rows = (
            (
                await s.execute(
                    text(
                        "SELECT action, changes, actor_user_id FROM audit_log WHERE entity_type = 'membership' ORDER BY id"
                    )
                )
            )
            .mappings()
            .all()
        )
    assert [r["action"] for r in rows] == [
        "create",
        "create",
        "update",
    ]  # owner, accepted viewer, one real change
    assert rows[2]["changes"] == {"role": {"old": "viewer", "new": "finance"}}
    assert rows[2]["actor_user_id"] == o.user_id


async def test_no_secrets_reach_the_log(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    o = await signup(client)
    await add_member(client, o, "admin")
    await client.put(
        f"/api/v1/orgs/{o.org_id}/settings",
        headers=o.headers,
        json={"name": "N", "bank_details": "ACCT 99887766"},
    )
    async with tenant_session(org_id=o.org_id) as s:
        dump = str(
            (await s.execute(text("SELECT changes::text FROM audit_log"))).scalars().all()
        ).lower()
    for needle in ("password", "token", "argon2", "99887766"):
        assert needle not in dump
