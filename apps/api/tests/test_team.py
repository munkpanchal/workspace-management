import asyncio

import httpx
from fastapi import FastAPI

from tests.conftest import Account, add_member, make_client, signup, unique_email


async def _member_id(c: httpx.AsyncClient, who: Account, target: Account) -> str:
    items = (await c.get(f"/api/v1/orgs/{who.org_id}/members", headers=who.headers)).json()["items"]
    return str(next(m["id"] for m in items if m["user_id"] == str(target.user_id)))


def _patch(
    c: httpx.AsyncClient, who: Account, member_id: str, body: dict[str, str]
) -> "asyncio.Future[httpx.Response]":
    return c.patch(f"/api/v1/orgs/{who.org_id}/members/{member_id}", headers=who.headers, json=body)  # type: ignore[return-value]


async def test_sole_owner_cannot_leave_the_owner_role(client: httpx.AsyncClient) -> None:
    owner = await signup(client)
    mid = await _member_id(client, owner, owner)
    for body in ({"role": "admin"}, {"status": "suspended"}):
        r = await _patch(client, owner, mid, body)
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "last_owner"


async def test_owner_can_hand_over_then_step_down(client: httpx.AsyncClient) -> None:
    owner = await signup(client)
    admin = await add_member(client, owner, "admin")
    assert (
        await _patch(client, owner, await _member_id(client, owner, admin), {"role": "owner"})
    ).status_code == 200
    assert (
        await _patch(client, owner, await _member_id(client, owner, owner), {"role": "admin"})
    ).status_code == 200


async def test_admin_cannot_touch_owners_or_grant_ownership(client: httpx.AsyncClient) -> None:
    owner = await signup(client)
    admin = await add_member(client, owner, "admin")
    viewer = await add_member(client, owner, "viewer")
    assert (
        await _patch(client, admin, await _member_id(client, admin, owner), {"role": "viewer"})
    ).status_code == 403
    assert (
        await _patch(client, admin, await _member_id(client, admin, viewer), {"role": "owner"})
    ).status_code == 403
    inv = await client.post(
        f"/api/v1/orgs/{owner.org_id}/invitations",
        headers=admin.headers,
        json={"email": unique_email(), "role": "owner"},
    )
    assert inv.status_code == 403
    ok = await _patch(client, admin, await _member_id(client, admin, viewer), {"role": "finance"})
    assert ok.status_code == 200 and ok.json()["role"] == "finance"


async def test_inviting_an_existing_member_is_a_conflict(client: httpx.AsyncClient) -> None:
    owner = await signup(client)
    r = await client.post(
        f"/api/v1/orgs/{owner.org_id}/invitations",
        headers=owner.headers,
        json={"email": owner.email, "role": "viewer"},
    )
    assert r.status_code == 409


async def test_concurrent_mutual_demotion_never_leaves_zero_owners(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    """Whichever interleaving happens, exactly one request wins and one owner remains.

    The loser gets 409 (blocked on the owner-row lock, then sees one owner) or 403
    (its role check ran after the winner committed). Both are correct.
    """
    for _ in range(5):
        a = await signup(client)
        b = await add_member(client, a, "owner")
        a_mid, b_mid = await _member_id(client, a, a), await _member_id(client, a, b)

        async def demote(who: Account, mid: str) -> tuple[int, Account]:
            async with make_client(app) as c:
                return (await _patch(c, who, mid, {"role": "viewer"})).status_code, who

        results = sorted(
            await asyncio.gather(demote(a, b_mid), demote(b, a_mid)), key=lambda r: r[0]
        )
        assert results[0][0] == 200 and results[1][0] in (403, 409), results
        # The account that demoted the other is the surviving owner, so it can still list.
        survivor = results[0][1]
        items = (
            await client.get(f"/api/v1/orgs/{a.org_id}/members", headers=survivor.headers)
        ).json()["items"]
        assert sum(1 for m in items if m["role"] == "owner") == 1


async def test_member_list_is_paginated_with_bounds(client: httpx.AsyncClient) -> None:
    owner = await signup(client)
    for _ in range(2):
        await add_member(client, owner, "viewer")
    url = f"/api/v1/orgs/{owner.org_id}/members"
    page = (await client.get(url, headers=owner.headers, params={"limit": 2})).json()
    assert (page["total"], len(page["items"]), page["limit"]) == (3, 2, 2)
    rest = (await client.get(url, headers=owner.headers, params={"limit": 2, "page": 2})).json()
    assert len(rest["items"]) == 1
    assert (await client.get(url, headers=owner.headers, params={"limit": 101})).status_code == 422
    default = (await client.get(url, headers=owner.headers)).json()
    assert default["limit"] == 25
