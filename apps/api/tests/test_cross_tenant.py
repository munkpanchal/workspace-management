import uuid

import httpx
from fastapi import FastAPI

from tests.conftest import Account, make_client, signup
from tests.routes import ID_KEYS, ROUTES, Ids, Route
from tests.world import seed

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


async def call(
    c: httpx.AsyncClient, route: Route, who: Account, org_id: uuid.UUID | str, ids: Ids
) -> httpx.Response:
    path = route.path.format(org_id=org_id, **ids)
    return await c.request(
        route.method, path, headers=who.headers, json=route.body(ids) if route.body else None
    )


async def _two_orgs(c: httpx.AsyncClient) -> tuple[Account, Ids, Account, Ids]:
    a, b = await signup(c), await signup(c)
    return a, await seed(c, a), b, await seed(c, b)


async def test_foreign_org_is_404_on_every_route(client: httpx.AsyncClient) -> None:
    a, a_ids, b, b_ids = await _two_orgs(client)
    for route in ROUTES:
        r = await call(client, route, a, b.org_id, b_ids)
        assert r.status_code == 404, f"{route.method} {route.path} leaked: {r.status_code}"
        assert r.json()["error"]["code"] == "not_found"


async def test_unknown_org_looks_the_same_as_foreign_org(client: httpx.AsyncClient) -> None:
    a, _, b, _ = await _two_orgs(client)
    foreign = await client.get(f"/api/v1/orgs/{b.org_id}/clients", headers=a.headers)
    missing = await client.get(f"/api/v1/orgs/{uuid.uuid4()}/clients", headers=a.headers)
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json()["error"]["message"] == missing.json()["error"]["message"]


async def test_foreign_resource_ids_are_404_inside_own_org(client: httpx.AsyncClient) -> None:
    """A's token and A's org, but B's ids in the path. Nothing of B's may be read or changed."""
    a, a_ids, b, b_ids = await _two_orgs(client)
    for route in (r for r in ROUTES if r.params):
        # Mix: keep A's ids and swap in only the foreign ones this route needs.
        mixed = {**a_ids, **{p: b_ids[p] for p in route.params}}
        r = await call(client, route, a, a.org_id, mixed)
        assert r.status_code == 404, f"{route.method} {route.path}: {r.status_code} {r.text}"
        if len(route.params) > 1:  # own parent, foreign child
            only_last = {**a_ids, route.params[-1]: b_ids[route.params[-1]]}
            r = await call(client, route, a, a.org_id, only_last)
            assert r.status_code == 404, (
                f"{route.method} {route.path} (child only): {r.status_code}"
            )
    # B's data is untouched.
    clients = (await client.get(f"/api/v1/orgs/{b.org_id}/clients", headers=b.headers)).json()
    assert clients["total"] == 1 and clients["items"][0]["id"] == b_ids["client_id"]
    costs = (
        await client.get(
            f"/api/v1/orgs/{b.org_id}/projects/{b_ids['project_id']}/costs", headers=b.headers
        )
    ).json()
    assert [c["id"] for c in costs["items"]] == [b_ids["cost_id"]]
    assert costs["items"][0].get("description") is None


async def test_bodies_that_name_a_foreign_id_are_rejected(client: httpx.AsyncClient) -> None:
    a, a_ids, b, b_ids = await _two_orgs(client)
    for route in (r for r in ROUTES if r.body_refs_foreign):
        r = await call(client, route, a, a.org_id, {**a_ids, "client_id": b_ids["client_id"]})
        assert r.status_code == 422, f"{route.method} {route.path}: {r.status_code}"
        assert "not found" in r.text.lower()


async def test_lists_never_contain_other_tenants_rows(client: httpx.AsyncClient) -> None:
    a, a_ids, b, b_ids = await _two_orgs(client)
    # period_start is a plain date shared by every seeded org, not a resource id.
    foreign_ids = {v for k, v in b_ids.items() if k != "period_start"} | {str(b.user_id), b.email}
    for route in (r for r in ROUTES if r.is_list or (r.method == "get" and r.params)):
        r = await call(client, route, a, a.org_id, a_ids)
        # A draft has no PDF yet: 409 is the correct answer for that one route.
        pdf_of_draft = route.path.endswith("/pdf") and r.status_code == 409
        # The draft preview needs the organization's state to compute tax: 422 until it is set.
        preview_not_ready = route.path.endswith("/preview") and r.status_code == 422
        assert r.status_code in (200, 403) or pdf_of_draft or preview_not_ready, route.path
        leaked = [i for i in foreign_ids if i in r.text]
        assert not leaked, f"{route.path} leaked {leaked}"


async def test_unauthenticated_is_401(app: FastAPI) -> None:
    ids = {k: str(uuid.uuid4()) for k in ID_KEYS}
    async with make_client(app) as c:
        for route in ROUTES:
            r = await c.request(route.method, route.path.format(org_id=uuid.uuid4(), **ids))
            assert r.status_code == 401, route.path
