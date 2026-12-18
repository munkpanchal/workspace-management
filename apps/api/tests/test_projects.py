import httpx
from sqlalchemy import text

from tests.conftest import Account, TenantSession, signup
from tests.world import COST_BODY, create_client, create_cost, create_project


def url(who: Account, path: str = "") -> str:
    return f"/api/v1/orgs/{who.org_id}/projects{path}"


def _fields(r: httpx.Response) -> set[str]:
    return {str(d["loc"][-1]) for d in r.json()["error"]["details"]}


async def test_create_normalises_code_and_defaults(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    cid = await create_client(client, o)
    r = await client.post(
        url(o),
        headers=o.headers,
        json={"client_id": cid, "code": " web-01 ", "name": "Site", "billing_type": "retainer"},
    )
    assert r.status_code == 201
    body = r.json()
    assert (body["code"], body["status"], body["budget_paise"]) == ("WEB-01", "active", 0)
    assert body["client_name"].startswith("Client ")


async def test_project_validation(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    cid = await create_client(client, o)
    base = {"client_id": cid, "code": "ABC1", "name": "N", "billing_type": "fixed"}
    assert (await client.post(url(o), headers=o.headers, json=base)).status_code == 201
    dup = await client.post(url(o), headers=o.headers, json=base)
    assert dup.status_code == 422 and _fields(dup) == {"code"}
    cases: list[tuple[dict[str, object], str]] = [
        ({"code": "x"}, "code"),
        ({"code": "bad code!"}, "code"),
        ({"budget_paise": -1}, "budget_paise"),
        ({"billing_type": "hourly"}, "billing_type"),
        ({"code": "D1", "start_date": "2026-05-01", "end_date": "2026-04-01"}, "end_date"),
        ({"code": "D2", "client_id": "00000000-0000-0000-0000-000000000000"}, "client_id"),
    ]
    for override, field in cases:
        r = await client.post(url(o), headers=o.headers, json={**base, **override})
        assert r.status_code == 422 and field in _fields(r), (override, r.text)
    await client.post(f"/api/v1/orgs/{o.org_id}/clients/{cid}/archive", headers=o.headers)
    archived = await client.post(url(o), headers=o.headers, json={**base, "code": "ARCH"})
    assert archived.status_code == 422 and "client_id" in _fields(archived)


async def test_patch_and_delete(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    pid = await create_project(client, o, await create_client(client, o), start_date="2026-04-01")
    r = await client.patch(
        url(o, f"/{pid}"),
        headers=o.headers,
        json={"status": "completed", "budget_paise": 5000000, "end_date": "2026-06-30"},
    )
    assert (r.json()["status"], r.json()["budget_paise"]) == ("completed", 5000000)
    bad = await client.patch(url(o, f"/{pid}"), headers=o.headers, json={"end_date": "2026-03-01"})
    assert bad.status_code == 422
    assert (
        await client.patch(url(o, f"/{pid}"), headers=o.headers, json={"code": "NEW"})
    ).status_code == 422  # code is immutable
    await create_cost(client, o, pid)
    blocked = await client.delete(url(o, f"/{pid}"), headers=o.headers)
    assert blocked.status_code == 409
    free = await create_project(client, o, await create_client(client, o))
    assert (await client.delete(url(o, f"/{free}"), headers=o.headers)).status_code == 204


async def test_list_filters_sort_and_cost_totals(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    c1, c2 = await create_client(client, o), await create_client(client, o)
    a = await create_project(client, o, c1, name="Alpha site", status="active")
    b = await create_project(
        client, o, c2, name="Beta app", billing_type="retainer", status="on_hold"
    )
    await create_cost(client, o, a, amount_paise=100)
    await create_cost(client, o, a, amount_paise=250)

    async def ids(**params: str) -> list[str]:
        r = await client.get(url(o), headers=o.headers, params=params)
        assert r.status_code == 200
        return [p["id"] for p in r.json()["items"]]

    assert set(await ids()) == {a, b}
    assert await ids(client_id=c2) == [b]
    assert await ids(status="on_hold") == [b]
    assert await ids(billing_type="retainer") == [b]
    assert await ids(q="alpha") == [a]
    listed = {p["id"]: p for p in (await client.get(url(o), headers=o.headers)).json()["items"]}
    assert (listed[a]["cost_total_paise"], listed[b]["cost_total_paise"]) == (350, 0)


async def test_costs_validation_and_listing(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    pid = await create_project(client, o, await create_client(client, o))
    costs = url(o, f"/{pid}/costs")
    for override in (
        {"amount_paise": 0},
        {"amount_paise": -5},
        {"category": "lunch"},
        {"incurred_on": "yesterday"},
        {"vendor_name": ""},
    ):
        assert (
            await client.post(costs, headers=o.headers, json={**COST_BODY, **override})
        ).status_code == 422
    for day in ("2026-04-01", "2026-06-01", "2026-05-01"):
        await create_cost(client, o, pid, incurred_on=day)
    dates = [c["incurred_on"] for c in (await client.get(costs, headers=o.headers)).json()["items"]]
    assert dates == ["2026-06-01", "2026-05-01", "2026-04-01"]  # newest first


async def _audit(
    tenant_session: TenantSession, org: Account, entity_type: str
) -> list[dict[str, object]]:
    async with tenant_session(org_id=org.org_id) as s:
        rows = (
            (
                await s.execute(
                    text(
                        "SELECT action, entity_id, changes, actor_user_id, request_id FROM audit_log WHERE entity_type = :t ORDER BY id"
                    ),
                    {"t": entity_type},
                )
            )
            .mappings()
            .all()
        )
    return [dict(r) for r in rows]


async def test_cost_changes_are_audited_with_changed_fields_only(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    o = await signup(client)
    pid = await create_project(client, o, await create_client(client, o))
    cid = await create_cost(client, o, pid)
    base = url(o, f"/{pid}/costs/{cid}")
    assert (
        await client.patch(
            base, headers=o.headers, json={"amount_paise": 999, "description": "retainer top-up"}
        )
    ).status_code == 200
    assert (
        await client.patch(base, headers=o.headers, json={"amount_paise": 999})
    ).status_code == 200  # no change
    assert (await client.delete(base, headers=o.headers)).status_code == 204

    rows = await _audit(tenant_session, o, "project_cost")
    assert [r["action"] for r in rows] == ["create", "update", "delete"]  # the no-op wrote nothing
    create, update, delete = rows
    assert create["changes"]["amount_paise"] == {"new": 150000}  # type: ignore[index]
    assert update["changes"] == {
        "amount_paise": {"old": 150000, "new": 999},
        "description": {"old": None, "new": "retainer top-up"},
    }
    assert delete["changes"]["amount_paise"] == {"old": 999}  # type: ignore[index]
    assert all(
        str(r["entity_id"]) == cid and r["actor_user_id"] == o.user_id and r["request_id"]
        for r in rows
    )
