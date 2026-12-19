from typing import Any

import httpx

from app.domain.numbering import today_ist
from tests.conftest import Account, add_member, signup
from tests.invoicing import base, new_invoice, ready_org
from tests.world import create_client, create_cost, create_project


async def _list(c: httpx.AsyncClient, who: Account, **params: Any) -> dict[str, Any]:
    r = await c.get(f"{base(who)}/audit-log", headers=who.headers, params=params)
    assert r.status_code == 200, r.text
    return r.json()  # type: ignore[no-any-return]


async def test_changes_show_up_newest_first_with_the_actor(client: httpx.AsyncClient) -> None:
    who = await signup(client)
    await ready_org(client, who)
    inv = await new_invoice(client, who)
    r = await client.patch(
        f"{base(who)}/invoices/{inv['id']}", headers=who.headers, json={"notes": "Thanks"}
    )
    assert r.status_code == 200, r.text

    page = await _list(client, who, entity_type="invoice", entity_id=inv["id"])
    items = page["items"]
    assert [i["action"] for i in items] == ["update", "create"]
    newest = items[0]
    assert newest["actor"]["email"] == who.email and newest["actor"]["id"] == str(who.user_id)
    assert newest["changes"]["notes"]["new"] == "Thanks"
    assert newest["request_id"]
    assert page["next_cursor"] is None


async def test_the_feed_pages_with_a_keyset_cursor_without_gaps_or_repeats(
    client: httpx.AsyncClient,
) -> None:
    who = await signup(client)
    cid = await create_client(client, who)
    pid = await create_project(client, who, cid)
    for _ in range(6):
        await create_cost(client, who, pid)

    everything = [i["id"] for i in (await _list(client, who, limit=100))["items"]]
    assert len(everything) >= 6 and everything == sorted(everything, reverse=True)

    seen: list[int] = []
    cursor: str | None = None
    for _ in range(20):
        params: dict[str, Any] = {"limit": 2}
        if cursor:
            params["cursor"] = cursor
        page = await _list(client, who, **params)
        seen += [i["id"] for i in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert seen == everything

    bad = await client.get(
        f"{base(who)}/audit-log", headers=who.headers, params={"cursor": "not-a-cursor"}
    )
    assert bad.status_code == 422


async def test_filters_narrow_by_entity_actor_and_ist_day(client: httpx.AsyncClient) -> None:
    owner = await signup(client)
    admin = await add_member(client, owner, "admin")
    cid = await create_client(client, owner)
    pid = await create_project(client, owner, cid)
    await create_cost(client, admin, pid)

    costs = (await _list(client, owner, entity_type="project_cost"))["items"]
    assert [c["actor"]["id"] for c in costs] == [str(admin.user_id)]
    by_admin = (
        await _list(client, owner, actor_id=str(admin.user_id), entity_type="project_cost")
    )["items"]
    assert len(by_admin) == 1
    by_owner = (
        await _list(client, owner, actor_id=str(owner.user_id), entity_type="project_cost")
    )["items"]
    assert by_owner == []

    today = today_ist().isoformat()
    assert (await _list(client, owner, date_from=today, date_to=today))["items"]
    assert (await _list(client, owner, date_from="2020-01-01", date_to="2020-01-02"))["items"] == []


async def test_secrets_never_reach_the_log(client: httpx.AsyncClient) -> None:
    owner = await signup(client)
    await add_member(client, owner, "viewer")
    r = await client.get(f"{base(owner)}/audit-log", headers=owner.headers, params={"limit": 100})
    text = r.text.lower()
    assert "membership" in text  # the role grant itself is recorded
    for forbidden in ("password", "token_hash", "refresh_token", "access_token"):
        assert forbidden not in text


async def test_only_owners_and_admins_can_read_it_and_only_their_own_org(
    client: httpx.AsyncClient,
) -> None:
    a, b = await signup(client), await signup(client)
    cid = await create_client(client, a)
    for role, allowed in (
        ("admin", True),
        ("finance", False),
        ("project_manager", False),
        ("viewer", False),
    ):
        who = await add_member(client, a, role)
        r = await client.get(f"{base(a)}/audit-log", headers=who.headers)
        assert (r.status_code == 200) is allowed, role
    mine = await client.get(f"{base(b)}/audit-log", headers=b.headers, params={"limit": 100})
    assert cid not in mine.text
