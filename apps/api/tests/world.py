"""Seed an organization with one of every resource, through the real API."""

import uuid

import httpx

from tests.conftest import Account, add_member


def unique_code() -> str:
    return "P" + uuid.uuid4().hex[:8].upper()


async def create_client(c: httpx.AsyncClient, who: Account, **extra: object) -> str:
    r = await c.post(
        f"/api/v1/orgs/{who.org_id}/clients",
        headers=who.headers,
        json={"name": f"Client {uuid.uuid4().hex[:8]}", **extra},
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def create_contact(c: httpx.AsyncClient, who: Account, client_id: str) -> str:
    r = await c.post(
        f"/api/v1/orgs/{who.org_id}/clients/{client_id}/contacts",
        headers=who.headers,
        json={"name": "Contact Person", "email": "contact@example.com"},
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def create_project(
    c: httpx.AsyncClient, who: Account, client_id: str, **extra: object
) -> str:
    r = await c.post(
        f"/api/v1/orgs/{who.org_id}/projects",
        headers=who.headers,
        json={
            "client_id": client_id,
            "code": unique_code(),
            "name": "Website",
            "billing_type": "fixed",
            **extra,
        },
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


COST_BODY = {
    "vendor_name": "Freelance Dev",
    "category": "freelancer",
    "amount_paise": 150000,
    "incurred_on": "2026-04-10",
}


async def create_cost(c: httpx.AsyncClient, who: Account, project_id: str, **extra: object) -> str:
    r = await c.post(
        f"/api/v1/orgs/{who.org_id}/projects/{project_id}/costs",
        headers=who.headers,
        json={**COST_BODY, **extra},
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def create_invoice(
    c: httpx.AsyncClient, who: Account, client_id: str, **extra: object
) -> str:
    r = await c.post(
        f"/api/v1/orgs/{who.org_id}/invoices",
        headers=who.headers,
        json={"client_id": client_id, "place_of_supply_state_code": "27", **extra},
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def seed(c: httpx.AsyncClient, owner: Account) -> dict[str, str]:
    """Ids of one resource of each kind, plus a viewer member."""
    viewer = await add_member(c, owner, "viewer")
    members = (await c.get(f"/api/v1/orgs/{owner.org_id}/members", headers=owner.headers)).json()[
        "items"
    ]
    client_id = await create_client(c, owner)
    project_id = await create_project(c, owner, client_id)
    return {
        "member_id": next(m["id"] for m in members if m["user_id"] == str(viewer.user_id)),
        "client_id": client_id,
        "contact_id": await create_contact(c, owner, client_id),
        "project_id": project_id,
        "cost_id": await create_cost(c, owner, project_id),
        "invoice_id": await create_invoice(c, owner, client_id),
    }


async def fresh(
    c: httpx.AsyncClient, owner: Account, ids: dict[str, str], kind: str
) -> dict[str, str]:
    """Replace one id with a new resource, for routes that destroy what they act on."""
    out = dict(ids)
    if kind == "client_id" or kind == "contact_id":
        out["client_id"] = await create_client(c, owner)
        if kind == "contact_id":
            out["contact_id"] = await create_contact(c, owner, out["client_id"])
    elif kind in ("project_id", "cost_id"):
        out["project_id"] = await create_project(c, owner, ids["client_id"])
        if kind == "cost_id":
            out["cost_id"] = await create_cost(c, owner, out["project_id"])
    elif kind == "invoice_id":
        out["invoice_id"] = await create_invoice(c, owner, ids["client_id"])
    return out
