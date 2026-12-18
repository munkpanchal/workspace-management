import httpx

from app.core.permissions import ROLES, has_permission
from tests.conftest import Account, add_member, signup
from tests.routes import ROUTES
from tests.test_cross_tenant import call
from tests.world import fresh, seed


async def _org_with_every_role(c: httpx.AsyncClient) -> dict[str, Account]:
    owner = await signup(c)
    accounts = {"owner": owner}
    for role in ROLES:
        if role != "owner":
            accounts[role] = await add_member(c, owner, role)
    return accounts


async def test_every_route_enforces_its_permission_for_every_role(
    client: httpx.AsyncClient,
) -> None:
    accounts = await _org_with_every_role(client)
    owner = accounts["owner"]
    ids = await seed(client, owner)

    for route in ROUTES:
        for role, who in accounts.items():
            use = await fresh(client, owner, ids, route.destroys) if route.destroys else ids
            r = await call(client, route, who, who.org_id, use)
            allowed = route.permission is None or has_permission(role, route.permission)
            if allowed:
                assert r.status_code not in (401, 403, 404), (
                    f"{role} should reach {route.method} {route.path}, got {r.status_code} {r.text}"
                )
            else:
                assert r.status_code == 403, (
                    f"{role} must be denied {route.method} {route.path}, got {r.status_code}"
                )


async def test_cost_fields_are_absent_for_roles_without_cost_read(
    client: httpx.AsyncClient,
) -> None:
    accounts = await _org_with_every_role(client)
    ids = await seed(client, accounts["owner"])
    org = accounts["owner"].org_id
    for role, who in accounts.items():
        can = has_permission(role, "cost:read")
        listed = (await client.get(f"/api/v1/orgs/{org}/projects", headers=who.headers)).json()
        detail = (
            await client.get(
                f"/api/v1/orgs/{org}/projects/{ids['project_id']}", headers=who.headers
            )
        ).json()
        for body in (listed["items"][0], detail):
            assert ("cost_total_paise" in body) is can, f"{role}: {sorted(body)}"
        if can:
            assert detail["cost_total_paise"] == 150000
    # Writes echo the same rule.
    pm = accounts["project_manager"]
    made = await client.patch(
        f"/api/v1/orgs/{org}/projects/{ids['project_id']}", headers=pm.headers, json={"name": "New"}
    )
    assert made.status_code == 200 and "cost_total_paise" not in made.json()
