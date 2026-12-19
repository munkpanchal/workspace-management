"""Helpers shared by the invoicing suites."""

import uuid
from typing import Any

import httpx

from tests.conftest import Account
from tests.world import create_client

LINE: dict[str, Any] = {
    "description": "Design work",
    "quantity": "2.5",
    "unit_price_paise": 10001,
    "gst_rate_bps": 1800,
    "sac_code": "998314",
}
# 2.5 x 10001 = 25002.5 -> 25003 taxable; 18% intra = 2250 CGST + 2250 SGST; inter = 4501 IGST.
TAXABLE, CGST, IGST = 25003, 2250, 4501


def base(who: Account) -> str:
    return f"/api/v1/orgs/{who.org_id}"


async def ready_org(
    c: httpx.AsyncClient, who: Account, *, state: str | None = "27", prefix: str | None = "DSG"
) -> None:
    body: dict[str, Any] = {"name": "Design Studio", "legal_name": "Design Studio LLP"}
    if state:
        body["state_code"] = state
    if prefix:
        body["invoice_prefix"] = prefix
    r = await c.put(f"{base(who)}/settings", headers=who.headers, json=body)
    assert r.status_code == 200, r.text


async def new_invoice(
    c: httpx.AsyncClient,
    who: Account,
    *,
    client_id: str | None = None,
    lines: list[dict[str, Any]] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    cid = client_id or await create_client(c, who, state_code="27")
    r = await c.post(
        f"{base(who)}/invoices",
        headers=who.headers,
        json={"client_id": cid, "lines": [LINE] if lines is None else lines, **extra},
    )
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


async def issue(c: httpx.AsyncClient, who: Account, invoice_id: str, **body: Any) -> httpx.Response:
    return await c.post(f"{base(who)}/invoices/{invoice_id}/issue", headers=who.headers, json=body)


def uid() -> str:
    return str(uuid.uuid4())
