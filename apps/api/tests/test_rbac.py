import httpx

from app.core.permissions import ROLES, has_permission
from tests.conftest import Account, add_member, signup
from tests.routes import ROUTES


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
    members = (
        await client.get(
            f"/api/v1/orgs/{accounts['owner'].org_id}/members", headers=accounts["owner"].headers
        )
    ).json()["items"]
    viewer_member = next(m["id"] for m in members if m["role"] == "viewer")

    for route in ROUTES:
        for role, who in accounts.items():
            path = route.path.format(org_id=who.org_id, member_id=viewer_member)
            payload = route.body() if route.body else None
            r = await client.request(route.method, path, headers=who.headers, json=payload)
            allowed = route.permission is None or has_permission(role, route.permission)
            if allowed:
                assert r.status_code not in (401, 403, 404), (
                    f"{role} should reach {route.method} {route.path}, got {r.status_code} {r.text}"
                )
            else:
                assert r.status_code == 403, (
                    f"{role} must be denied {route.method} {route.path}, got {r.status_code}"
                )
