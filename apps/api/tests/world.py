"""Seed an organization with one of every resource, through the real API."""

import uuid
from typing import Any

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


_LINE = {
    "description": "Work",
    "quantity": "1",
    "unit_price_paise": 100000,
    "gst_rate_bps": 1800,
}


async def create_issued_invoice(c: httpx.AsyncClient, who: Account, client_id: str) -> str:
    """Taxable 1000.00, IGST or CGST+SGST 180.00: total 118000 paise. The org must be ready."""
    inv = await create_invoice(c, who, client_id, lines=[_LINE])
    r = await c.post(
        f"/api/v1/orgs/{who.org_id}/invoices/{inv}/issue", headers=who.headers, json={}
    )
    assert r.status_code == 200, r.text
    return inv


async def create_payment(
    c: httpx.AsyncClient,
    who: Account,
    client_id: str,
    amount_paise: int = 500000,
    allocations: list[dict[str, object]] | None = None,
    **extra: object,
) -> dict[str, Any]:
    r = await c.post(
        f"/api/v1/orgs/{who.org_id}/payments",
        headers=who.headers,
        json={
            "client_id": client_id,
            "received_on": "2026-04-10",
            "method": "bank_transfer",
            "amount_paise": amount_paise,
            "allocations": allocations or [],
            **extra,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


RETAINER = {
    "title": "Monthly SEO",
    "monthly_amount_paise": 5000000,
    "gst_rate_bps": 1800,
    "billing_day": 5,
    "start_date": "2026-01-01",
}


async def create_retainer(
    c: httpx.AsyncClient, who: Account, client_id: str, **extra: object
) -> dict[str, Any]:
    r = await c.post(
        f"/api/v1/orgs/{who.org_id}/retainers",
        headers=who.headers,
        json={"client_id": client_id, **RETAINER, **extra},
    )
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


async def create_skipped_retainer(c: httpx.AsyncClient, who: Account, client_id: str) -> str:
    """A retainer whose first month is skipped: gives period routes something to act on."""
    rid = str((await create_retainer(c, who, client_id))["id"])
    r = await c.post(
        f"/api/v1/orgs/{who.org_id}/retainers/{rid}/periods/2026-01-01/skip", headers=who.headers
    )
    assert r.status_code == 204, r.text
    return rid


async def seed(c: httpx.AsyncClient, owner: Account) -> dict[str, str]:
    """Ids of one resource of each kind, plus a viewer member."""
    viewer = await add_member(c, owner, "viewer")
    members = (await c.get(f"/api/v1/orgs/{owner.org_id}/members", headers=owner.headers)).json()[
        "items"
    ]
    client_id = await create_client(c, owner, state_code="27")
    project_id = await create_project(c, owner, client_id)
    await c.put(
        f"/api/v1/orgs/{owner.org_id}/settings",
        headers=owner.headers,
        json={"name": "Seed Org", "state_code": "27", "invoice_prefix": "SEED"},
    )
    issued = await create_issued_invoice(c, owner, client_id)
    payment = await create_payment(
        c, owner, client_id, allocations=[{"invoice_id": issued, "cash_paise": 100}]
    )
    return {
        "retainer_id": await create_skipped_retainer(c, owner, client_id),
        "period_start": "2026-01-01",
        "payment_id": payment["id"],
        "allocation_id": payment["allocations"][0]["id"],
        "issued_invoice_id": issued,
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
    elif kind == "retainer_id":
        out["retainer_id"] = await create_skipped_retainer(c, owner, ids["client_id"])
    elif kind in ("payment_id", "allocation_id"):
        made = await create_payment(
            c,
            owner,
            ids["client_id"],
            allocations=[{"invoice_id": ids["issued_invoice_id"], "cash_paise": 100}]
            if kind == "allocation_id"
            else [],
        )
        out["payment_id"] = made["id"]
        if kind == "allocation_id":
            out["allocation_id"] = made["allocations"][0]["id"]
    return out
