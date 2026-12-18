import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine

from tests.conftest import RUNTIME_URL, TenantSession, add_member, signup


async def test_runtime_role_is_unprivileged(tenant_session: TenantSession) -> None:
    async with tenant_session() as s:
        row = (
            await s.execute(
                text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
            )
        ).one()
        assert tuple(row) == (False, False)
        owned = (
            await s.execute(
                text(
                    "SELECT count(*) FROM pg_tables WHERE schemaname = 'public' AND tableowner = current_user"
                )
            )
        ).scalar_one()
        assert owned == 0


async def test_every_tenant_table_has_forced_rls_and_a_policy(
    tenant_session: TenantSession,
) -> None:
    """Guards future migrations: a new org_id table without RLS fails here."""
    async with tenant_session() as s:
        rows = (
            await s.execute(
                text(
                    """
                    SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
                           (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid) AS policies
                    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public' AND c.relkind = 'r'
                      AND (c.relname IN ('organizations', 'memberships')
                           OR EXISTS (SELECT 1 FROM pg_attribute a
                                      WHERE a.attrelid = c.oid AND a.attname = 'org_id'))
                    """
                )
            )
        ).all()
    assert {r.relname for r in rows} >= {"organizations", "memberships", "invitations"}
    for r in rows:
        assert r.relrowsecurity and r.relforcerowsecurity and r.policies > 0, r.relname


async def _two_tenants(c: httpx.AsyncClient):  # type: ignore[no-untyped-def]
    a = await signup(c)
    b = await signup(c)
    await add_member(c, b, "viewer")  # also creates an invitation row in B
    await c.post(
        f"/api/v1/orgs/{b.org_id}/invitations",
        headers=b.headers,
        json={"email": "pending@example.com", "role": "viewer"},
    )
    return a, b


@pytest.mark.parametrize("table", ["organizations", "memberships", "invitations"])
async def test_no_tenant_setting_returns_zero_rows(
    client: httpx.AsyncClient, tenant_session: TenantSession, table: str
) -> None:
    await _two_tenants(client)
    async with tenant_session() as s:
        assert (await s.execute(text(f"SELECT count(*) FROM {table}"))).scalar_one() == 0  # noqa: S608


async def test_org_a_sees_no_org_b_rows(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    a, b = await _two_tenants(client)
    async with tenant_session(org_id=a.org_id) as s:
        for table, col in (
            ("organizations", "id"),
            ("memberships", "org_id"),
            ("invitations", "org_id"),
        ):
            ids = (await s.execute(text(f"SELECT DISTINCT {col} FROM {table}"))).scalars().all()  # noqa: S608
            assert set(ids) <= {a.org_id}, table
        assert (
            await s.execute(
                text("SELECT count(*) FROM memberships WHERE org_id = :o"), {"o": b.org_id}
            )
        ).scalar_one() == 0


async def test_cannot_write_into_another_tenant(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    a, b = await _two_tenants(client)

    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(org_id=a.org_id) as s:
            await s.execute(
                text("INSERT INTO memberships (org_id, user_id, role) VALUES (:o, :u, 'viewer')"),
                {"o": b.org_id, "u": a.user_id},
            )
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(org_id=a.org_id) as s:
            await s.execute(
                text(
                    "INSERT INTO invitations (org_id, email, role, token_hash, expires_at, invited_by) "
                    "VALUES (:o, 'x@example.com', 'viewer', 'h', now(), :u)"
                ),
                {"o": b.org_id, "u": a.user_id},
            )
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(org_id=a.org_id) as s:
            await s.execute(
                text("INSERT INTO organizations (id, name, slug) VALUES (:o, 'x', 'x-slug')"),
                {"o": b.org_id},
            )
    # Updates and deletes against B's rows touch nothing.
    async with tenant_session(org_id=a.org_id) as s:
        up = await s.execute(
            text("UPDATE memberships SET role = 'viewer' WHERE org_id = :o"), {"o": b.org_id}
        )
        de = await s.execute(text("DELETE FROM memberships WHERE org_id = :o"), {"o": b.org_id})
        assert (up.rowcount, de.rowcount) == (0, 0)  # type: ignore[attr-defined,unused-ignore]
    # Moving an own row to B is rejected by WITH CHECK.
    with pytest.raises(DBAPIError, match="row-level security"):
        async with tenant_session(org_id=a.org_id) as s:
            await s.execute(
                text("UPDATE memberships SET org_id = :b WHERE org_id = :a"),
                {"a": a.org_id, "b": b.org_id},
            )


async def test_user_sees_only_own_memberships_without_a_tenant(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    a, b = await _two_tenants(client)
    # A is also invited to B, so A belongs to two orgs.
    both = await add_member(client, b, "viewer", email=a.email)
    assert both.user_id == a.user_id
    async with tenant_session(user_id=a.user_id) as s:
        orgs = set((await s.execute(text("SELECT org_id FROM memberships"))).scalars().all())
        assert orgs == {a.org_id, b.org_id}
        visible_orgs = set((await s.execute(text("SELECT id FROM organizations"))).scalars().all())
        assert visible_orgs == {a.org_id, b.org_id}
        # Another member of B is not visible without B as the current org.
        users = set((await s.execute(text("SELECT user_id FROM memberships"))).scalars().all())
        assert users == {a.user_id}
    async with tenant_session(user_id=a.user_id) as s:
        # Membership writes still need a matching current org.
        with pytest.raises(DBAPIError, match="row-level security"):
            await s.execute(
                text("INSERT INTO memberships (org_id, user_id, role) VALUES (:o, :u, 'owner')"),
                {"o": uuid.uuid4(), "u": a.user_id},
            )


async def test_reused_connection_without_setting_yields_zero_rows_not_an_error(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    """After a transaction-local set_config, the GUC reads '' (not NULL) on that connection."""
    from sqlalchemy.ext.asyncio import create_async_engine

    a, _ = await _two_tenants(client)
    single = create_async_engine(RUNTIME_URL, pool_size=1, max_overflow=0)
    try:
        async with single.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.current_org', :v, true)"), {"v": str(a.org_id)}
            )
            assert (await conn.execute(text("SELECT count(*) FROM memberships"))).scalar_one() >= 1
        async with single.begin() as conn:
            assert (await conn.execute(text("SELECT count(*) FROM memberships"))).scalar_one() == 0
    finally:
        await single.dispose()


TENANT_TABLES = ["org_settings", "clients", "contacts", "projects", "project_costs", "audit_log"]


async def _org_with_data(c: httpx.AsyncClient):  # type: ignore[no-untyped-def]
    from tests.world import seed

    acct = await signup(c)
    ids = await seed(c, acct)
    await c.get(
        f"/api/v1/orgs/{acct.org_id}/settings", headers=acct.headers
    )  # creates org_settings
    return acct, ids


@pytest.mark.parametrize("table", TENANT_TABLES)
async def test_phase2_tables_isolate_tenants(
    client: httpx.AsyncClient, tenant_session: TenantSession, table: str
) -> None:
    a, _ = await _org_with_data(client)
    b, _ = await _org_with_data(client)
    async with tenant_session() as s:
        assert (await s.execute(text(f"SELECT count(*) FROM {table}"))).scalar_one() == 0  # noqa: S608
    async with tenant_session(org_id=a.org_id) as s:
        seen = set((await s.execute(text(f"SELECT DISTINCT org_id FROM {table}"))).scalars().all())  # noqa: S608
        assert seen == {a.org_id}
        up = (
            await s.execute(text(f"DELETE FROM {table} WHERE org_id = :o"), {"o": b.org_id})
            if table != "audit_log"
            else None
        )  # noqa: S608
        if up is not None:
            assert up.rowcount == 0  # type: ignore[attr-defined,unused-ignore]


async def test_children_cannot_point_at_another_tenants_parent(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    """Composite foreign keys: A's org_id with B's client id is rejected by the database itself."""
    a, _ = await _org_with_data(client)
    b, b_ids = await _org_with_data(client)
    cases = [
        (
            "INSERT INTO projects (org_id, client_id, code, name, billing_type) VALUES (:o, :c, 'XPROJ', 'x', 'fixed')",
            {"c": b_ids["client_id"]},
        ),
        (
            "INSERT INTO contacts (org_id, client_id, name) VALUES (:o, :c, 'x')",
            {"c": b_ids["client_id"]},
        ),
        (
            "INSERT INTO project_costs (org_id, project_id, vendor_name, category, amount_paise, incurred_on, created_by) "
            "VALUES (:o, :c, 'v', 'tool', 1, '2026-04-01', :u)",
            {"c": b_ids["project_id"], "u": a.user_id},
        ),
    ]
    for sql, params in cases:
        with pytest.raises(DBAPIError, match="foreign key"):
            async with tenant_session(org_id=a.org_id) as s:
                await s.execute(text(sql), {"o": a.org_id, **params})


async def test_money_and_enum_checks_hold_in_the_database(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    a, ids = await _org_with_data(client)
    bad = [
        "UPDATE project_costs SET amount_paise = 0",
        "UPDATE projects SET budget_paise = -1",
        "UPDATE projects SET status = 'weird'",
        "UPDATE clients SET gstin = '27ABCDE1234F1Z5', state_code = '29'",
        "UPDATE clients SET pan = 'bad'",
        "UPDATE projects SET start_date = '2026-05-01', end_date = '2026-04-01'",
    ]
    for sql in bad:
        with pytest.raises(DBAPIError, match="check constraint"):
            async with tenant_session(org_id=a.org_id) as s:
                await s.execute(text(sql))
