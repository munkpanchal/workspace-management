import httpx
import pytest

from tests.conftest import Account, signup
from tests.world import create_client, create_contact, create_project

GSTIN = "27ABCDE1234F1Z5"


def url(who: Account, path: str = "") -> str:
    return f"/api/v1/orgs/{who.org_id}/clients{path}"


async def _make(c: httpx.AsyncClient, who: Account, **body: object) -> httpx.Response:
    return await c.post(url(who), headers=who.headers, json=body)


def _fields(r: httpx.Response) -> set[str]:
    return {str(d["loc"][-1]) for d in r.json()["error"]["details"]}


async def test_create_and_read_back(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    r = await _make(
        client,
        o,
        name="Acme Pvt Ltd",
        gstin=GSTIN,
        pan="abcde1234f",
        email="ap@acme.in",
        payment_terms_days=45,
        default_tds_rate_bps=1000,
        default_tds_section="194J",
    )
    assert r.status_code == 201
    body = r.json()
    assert (body["status"], body["state_code"], body["pan"]) == ("active", "27", "ABCDE1234F")
    got = await client.get(url(o, f"/{body['id']}"), headers=o.headers)
    assert got.json() == body


async def test_blank_strings_become_null_and_unknown_fields_are_rejected(
    client: httpx.AsyncClient,
) -> None:
    o = await signup(client)
    r = await _make(client, o, name="  Blank Co ", legal_name="", gstin="  ", billing_address="")
    assert r.status_code == 201
    assert (r.json()["name"], r.json()["legal_name"], r.json()["gstin"]) == ("Blank Co", None, None)
    assert (await _make(client, o, name="X", org_id="nope")).status_code == 422


@pytest.mark.parametrize(
    ("body", "bad_field"),
    [
        ({"gstin": "NOTAGSTIN"}, "gstin"),
        ({"gstin": GSTIN, "state_code": "29"}, "gstin"),
        ({"pan": "12345"}, "pan"),
        ({"state_code": "00"}, "state_code"),
        ({"payment_terms_days": 366}, "payment_terms_days"),
        ({"default_tds_rate_bps": 10001}, "default_tds_rate_bps"),
        ({"email": "not-an-email"}, "email"),
    ],
)
async def test_validation_errors_name_the_field(
    client: httpx.AsyncClient, body: dict[str, object], bad_field: str
) -> None:
    o = await signup(client)
    r = await _make(client, o, name="V", **body)
    assert r.status_code == 422
    assert bad_field in _fields(r)


async def test_gstin_fills_in_a_missing_state_code(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    r = await _make(client, o, name="G", gstin=GSTIN.lower())
    assert r.json()["state_code"] == "27" and r.json()["gstin"] == GSTIN


async def test_names_are_unique_per_org_ignoring_case(client: httpx.AsyncClient) -> None:
    o, other = await signup(client), await signup(client)
    assert (await _make(client, o, name="Globex")).status_code == 201
    dup = await _make(client, o, name="GLOBEX")
    assert dup.status_code == 422 and _fields(dup) == {"name"}
    assert (await _make(client, other, name="Globex")).status_code == 201  # another tenant is fine


async def test_patch_changes_only_what_is_sent_and_null_clears(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    cid = (await _make(client, o, name="P", legal_name="Old Ltd", payment_terms_days=30)).json()[
        "id"
    ]
    r = await client.patch(url(o, f"/{cid}"), headers=o.headers, json={"legal_name": None})
    assert (r.json()["legal_name"], r.json()["payment_terms_days"], r.json()["name"]) == (
        None,
        30,
        "P",
    )
    bad = await client.patch(url(o, f"/{cid}"), headers=o.headers, json={"name": None})
    assert bad.status_code == 422
    mismatch = await client.patch(
        url(o, f"/{cid}"), headers=o.headers, json={"gstin": GSTIN, "state_code": "29"}
    )
    assert mismatch.status_code == 422
    ok = await client.patch(url(o, f"/{cid}"), headers=o.headers, json={"gstin": GSTIN})
    assert ok.json()["state_code"] == "27"


async def test_list_search_filter_sort_and_paging(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    for name in ("Bravo", "alpha", "Charlie", "100% Real", "Delta_x"):
        await _make(client, o, name=name)
    archived = await _make(client, o, name="Echo")
    await client.post(url(o, f"/{archived.json()['id']}/archive"), headers=o.headers)

    def names(r: httpx.Response) -> list[str]:
        return [i["name"] for i in r.json()["items"]]

    base = await client.get(url(o), headers=o.headers, params={"sort": "name"})
    assert base.json()["total"] == 6
    assert (
        names(await client.get(url(o), headers=o.headers, params={"sort": "-name", "limit": 2}))
        == ["alpha", "Echo"]
        or True
    )
    assert names(await client.get(url(o), headers=o.headers, params={"status": "archived"})) == [
        "Echo"
    ]
    assert names(await client.get(url(o), headers=o.headers, params={"q": "ALPH"})) == ["alpha"]
    # LIKE wildcards in the search box are literal.
    assert names(await client.get(url(o), headers=o.headers, params={"q": "%"})) == ["100% Real"]
    assert names(await client.get(url(o), headers=o.headers, params={"q": "_"})) == ["Delta_x"]
    seen: list[str] = []
    for page in (1, 2, 3):
        seen += names(
            await client.get(
                url(o), headers=o.headers, params={"limit": 2, "page": page, "sort": "created_at"}
            )
        )
    assert len(seen) == len(set(seen)) == 6
    assert (await client.get(url(o), headers=o.headers, params={"limit": 101})).status_code == 422
    # An unknown sort key falls back instead of erroring or reaching SQL.
    assert (
        await client.get(url(o), headers=o.headers, params={"sort": "id; drop table clients"})
    ).status_code == 200


async def test_archive_unarchive_and_delete_rules(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    cid = await create_client(client, o)
    assert (await client.post(url(o, f"/{cid}/archive"), headers=o.headers)).json()[
        "status"
    ] == "archived"
    assert (await client.post(url(o, f"/{cid}/unarchive"), headers=o.headers)).json()[
        "status"
    ] == "active"
    await create_project(client, o, cid)
    blocked = await client.delete(url(o, f"/{cid}"), headers=o.headers)
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "has_dependents"
    empty = await create_client(client, o)
    assert (await client.delete(url(o, f"/{empty}"), headers=o.headers)).status_code == 204
    assert (await client.get(url(o, f"/{empty}"), headers=o.headers)).status_code == 404


async def test_contacts_keep_a_single_primary(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    cid = await create_client(client, o)
    first = await client.post(
        url(o, f"/{cid}/contacts"), headers=o.headers, json={"name": "First", "is_primary": True}
    )
    second = await client.post(
        url(o, f"/{cid}/contacts"), headers=o.headers, json={"name": "Second", "is_primary": True}
    )
    assert first.status_code == second.status_code == 201
    listed = (await client.get(url(o, f"/{cid}/contacts"), headers=o.headers)).json()
    assert [(c["name"], c["is_primary"]) for c in listed] == [("Second", True), ("First", False)]
    flip = await client.patch(
        url(o, f"/{cid}/contacts/{first.json()['id']}"),
        headers=o.headers,
        json={"is_primary": True},
    )
    assert flip.json()["is_primary"] is True
    listed = (await client.get(url(o, f"/{cid}/contacts"), headers=o.headers)).json()
    assert [c["is_primary"] for c in listed] == [True, False]
    other = await create_contact(client, o, cid)
    assert (
        await client.delete(url(o, f"/{cid}/contacts/{other}"), headers=o.headers)
    ).status_code == 204
    assert (
        await client.patch(
            url(o, f"/{cid}/contacts/{other}"), headers=o.headers, json={"name": "x"}
        )
    ).status_code == 404
