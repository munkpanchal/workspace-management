import httpx
from sqlalchemy import text

from tests.conftest import TenantSession, add_member, signup


async def test_defaults_are_created_on_first_read(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    viewer = await add_member(client, o, "viewer")
    r = await client.get(
        f"/api/v1/orgs/{o.org_id}/settings", headers=viewer.headers
    )  # any member may read
    assert r.status_code == 200
    body = r.json()
    assert (
        body["default_payment_terms_days"],
        body["default_gst_rate_bps"],
        body["invoice_prefix"],
    ) == (30, 1800, None)
    assert body["name"].startswith("Org ")


async def test_put_updates_org_profile_and_settings_and_audits_masked_bank_details(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    o = await signup(client)
    body = {
        "name": "Design Studio",
        "legal_name": "Design Studio LLP",
        "gstin": "27ABCDE1234F1Z5",
        "pan": "ABCDE1234F",
        "address": "Mumbai",
        "invoice_prefix": "dsg",
        "default_payment_terms_days": 15,
        "default_gst_rate_bps": 1200,
        "default_sac": "998314",
        "bank_details": "HDFC 1234567890 IFSC HDFC0000001",
        "invoice_footer": "Thank you",
    }
    r = await client.put(f"/api/v1/orgs/{o.org_id}/settings", headers=o.headers, json=body)
    assert r.status_code == 200
    out = r.json()
    assert (out["invoice_prefix"], out["state_code"], out["name"]) == ("DSG", "27", "Design Studio")
    me = (await client.get("/api/v1/me", headers=o.headers)).json()
    assert me["memberships"][0]["org_name"] == "Design Studio"

    async with tenant_session(org_id=o.org_id) as s:
        row = (
            await s.execute(
                text("SELECT changes FROM audit_log WHERE entity_type = 'org_settings'")
            )
        ).scalar_one()
    assert row["bank_details"] == {"old": "[changed]", "new": "[changed]"}
    assert "HDFC" not in str(row)
    assert row["invoice_prefix"] == {"old": None, "new": "DSG"}
    assert "default_sac" in row and "name" in row

    # Saving the same values again records nothing.
    await client.put(f"/api/v1/orgs/{o.org_id}/settings", headers=o.headers, json=body)
    async with tenant_session(org_id=o.org_id) as s:
        count = (
            await s.execute(
                text("SELECT count(*) FROM audit_log WHERE entity_type = 'org_settings'")
            )
        ).scalar_one()
    assert count == 1


async def test_put_validation(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    url = f"/api/v1/orgs/{o.org_id}/settings"
    for bad in (
        {"name": "X", "invoice_prefix": "TOOLONG"},
        {"name": "X", "invoice_prefix": "a"},
        {"name": "X", "default_payment_terms_days": 400},
        {"name": "X", "default_sac": "12"},
        {"name": "X", "gstin": "27ABCDE1234F1Z5", "state_code": "29"},
        {"name": ""},
        {"name": "X", "unknown": 1},
    ):
        assert (await client.put(url, headers=o.headers, json=bad)).status_code == 422, bad
