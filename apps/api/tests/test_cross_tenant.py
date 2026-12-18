import uuid

import httpx
from fastapi import FastAPI

from tests.conftest import Account, add_member, make_client, signup
from tests.routes import ROUTES, Route

TENANT_PREFIX = "/api/v1/orgs/{org_id}"


def test_registry_covers_every_tenant_route(app: FastAPI) -> None:
    documented = {
        (method, path)
        for path, item in app.openapi()["paths"].items()
        if path.startswith(TENANT_PREFIX)
        for method in item
        if method in {"get", "post", "put", "patch", "delete"}
    }
    registered = {(r.method, r.path) for r in ROUTES}
    assert documented - registered == set(), "tenant routes missing from tests/routes.py"
    assert registered - documented == set(), "registry lists routes that no longer exist"


async def _request(
    c: httpx.AsyncClient,
    route: Route,
    who: Account,
    org_id: uuid.UUID,
    params: dict[str, uuid.UUID],
) -> httpx.Response:
    path = route.path.format(org_id=org_id, **params)
    payload = route.body() if route.body else None
    return await c.request(route.method, path, headers=who.headers, json=payload)


async def _two_orgs(c: httpx.AsyncClient) -> tuple[Account, Account, uuid.UUID]:
    a = await signup(c)
    b = await signup(c)
    b_viewer = await add_member(c, b, "viewer")
    members = (await c.get(f"/api/v1/orgs/{b.org_id}/members", headers=b.headers)).json()["items"]
    b_member_id = next(m["id"] for m in members if m["user_id"] == str(b_viewer.user_id))
    return a, b, uuid.UUID(b_member_id)


async def test_foreign_org_is_404_on_every_route(client: httpx.AsyncClient) -> None:
    a, b, b_member = await _two_orgs(client)
    params = {"member_id": b_member}
    for route in ROUTES:
        r = await _request(client, route, a, b.org_id, params)
        assert r.status_code == 404, f"{route.method} {route.path} leaked: {r.status_code}"
        assert r.json()["error"]["code"] == "not_found"


async def test_unknown_org_looks_the_same_as_foreign_org(client: httpx.AsyncClient) -> None:
    a, b, b_member = await _two_orgs(client)
    foreign = await client.get(f"/api/v1/orgs/{b.org_id}/members", headers=a.headers)
    missing = await client.get(f"/api/v1/orgs/{uuid.uuid4()}/members", headers=a.headers)
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json()["error"]["message"] == missing.json()["error"]["message"]


async def test_foreign_resource_ids_are_404_inside_own_org(client: httpx.AsyncClient) -> None:
    a, b, b_member = await _two_orgs(client)
    params = {"member_id": b_member}
    for route in (r for r in ROUTES if r.resource_params):
        r = await _request(client, route, a, a.org_id, params)
        assert r.status_code == 404, f"{route.method} {route.path}: {r.status_code}"
    # And the foreign row was not touched.
    members = (await client.get(f"/api/v1/orgs/{b.org_id}/members", headers=b.headers)).json()
    assert {m["role"] for m in members["items"]} == {"owner", "viewer"}


async def test_lists_never_contain_other_tenants_rows(client: httpx.AsyncClient) -> None:
    a, b, _ = await _two_orgs(client)
    for route in (r for r in ROUTES if r.is_list):
        body = (await _request(client, route, a, a.org_id, {})).json()
        assert body["total"] == 1
        assert [m["email"] for m in body["items"]] == [a.email]


async def test_unauthenticated_is_401(app: FastAPI) -> None:
    async with make_client(app) as c:
        for route in ROUTES:
            path = route.path.format(org_id=uuid.uuid4(), member_id=uuid.uuid4())
            r = await c.request(route.method, path)
            assert r.status_code == 401
