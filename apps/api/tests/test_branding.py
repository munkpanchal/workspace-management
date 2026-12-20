import io
import uuid

import httpx
from PIL import Image
from sqlalchemy import text

from app.core.storage import get_storage, org_key
from app.services.invoice_pdf import brand_palette
from app.tasks.invoices import _logo_bytes
from tests.conftest import TenantSession, add_member, signup
from tests.invoicing import issue, new_invoice, ready_org

_SETTINGS = {"name": "Brand Co"}


def _image(fmt: str = "PNG", size: tuple[int, int] = (300, 100)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buf, format=fmt)
    return buf.getvalue()


async def _put_logo(
    c: httpx.AsyncClient, org: uuid.UUID, headers: dict[str, str], body: bytes, ctype: str
) -> httpx.Response:
    return await c.put(
        f"/api/v1/orgs/{org}/settings/logo",
        headers={**headers, "content-type": ctype},
        content=body,
    )


def test_brand_palette_picks_readable_text() -> None:
    assert brand_palette("#F6D246")["on_fill"] == "#1a1a1a"  # yellow: ink
    assert brand_palette("#1E3A8A")["on_fill"] == "#ffffff"  # navy: white
    assert brand_palette(None) == {"fill": "#1f2937", "on_fill": "#ffffff"}
    assert brand_palette("not a colour")["fill"] == "#1f2937"


async def test_brand_fields_round_trip_and_are_validated(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    url = f"/api/v1/orgs/{o.org_id}/settings"
    good = {
        **_SETTINGS,
        "brand_color": "#F6D246",
        "website": "www.example.com",
        "contact_phone": "+91 75001 27008",
        "contact_email": "hello@example.com",
        "signatory_name": "Mayank Panchal",
    }
    r = await client.put(url, headers=o.headers, json=good)
    assert r.status_code == 200
    assert {k: r.json()[k] for k in good} == good
    for field, bad in (
        ("brand_color", "yellow"),
        ("brand_color", "#FFF"),
        ("website", "javascript:alert(1)<x>"),
        ("contact_email", "nope"),
        ("contact_phone", "call me"),
    ):
        r = await client.put(url, headers=o.headers, json={**good, field: bad})
        assert r.status_code == 422, (field, bad)


async def test_logo_upload_is_normalised_and_removable(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    for fmt, ctype in (("PNG", "image/png"), ("JPEG", "image/jpeg")):
        r = await _put_logo(client, o.org_id, o.headers, _image(fmt), ctype)
        assert r.status_code == 200, r.text
        assert r.json()["logo_url"]
    r = await client.delete(f"/api/v1/orgs/{o.org_id}/settings/logo", headers=o.headers)
    assert r.status_code == 200 and r.json()["logo_url"] is None


async def test_logo_upload_refuses_bad_input(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><image href="http://169.254.169.254/"/></svg>'
    cases = [
        (svg, "image/png", 422),  # declared PNG, is not an image
        (_image("GIF"), "image/png", 422),  # a real image in a format we do not accept
        (b"", "image/png", 422),
        (_image(), "image/svg+xml", 415),
        (_image(), "text/plain", 415),
        (b"\x89PNG" + b"0" * (600 * 1024), "image/png", 413),
        (_image(size=(8, 8)), "image/png", 422),
    ]
    for body, ctype, status in cases:
        r = await _put_logo(client, o.org_id, o.headers, body, ctype)
        assert r.status_code == status, (ctype, len(body), r.status_code, r.text[:120])
    after = await client.get(f"/api/v1/orgs/{o.org_id}/settings", headers=o.headers)
    assert after.json()["logo_url"] is None


async def test_only_org_managers_may_change_the_logo(client: httpx.AsyncClient) -> None:
    o = await signup(client)
    viewer = await add_member(client, o, "viewer")
    r = await _put_logo(client, o.org_id, viewer.headers, _image(), "image/png")
    assert r.status_code == 403
    r = await client.delete(f"/api/v1/orgs/{o.org_id}/settings/logo", headers=viewer.headers)
    assert r.status_code == 403


async def test_branding_is_snapshotted_at_issue_and_later_edits_do_not_change_it(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    who = await signup(client)
    await ready_org(client, who)
    url = f"/api/v1/orgs/{who.org_id}/settings"
    current = (await client.get(url, headers=who.headers)).json()
    body = {k: v for k, v in current.items() if k != "logo_url"}
    r = await client.put(url, headers=who.headers, json={**body, "brand_color": "#F6D246"})
    assert r.status_code == 200, r.text
    r = await _put_logo(client, who.org_id, who.headers, _image(), "image/png")
    assert r.status_code == 200
    inv = await new_invoice(client, who)
    assert (await issue(client, who, inv["id"])).status_code == 200

    async def snapshot() -> dict[str, str]:
        async with tenant_session(org_id=who.org_id) as s:
            row = (
                await s.execute(
                    text("SELECT org_snapshot FROM invoices WHERE id = :i"), {"i": inv["id"]}
                )
            ).one()
        return dict(row.org_snapshot)

    first = await snapshot()
    key = first["logo_key"]
    assert first["brand_color"] == "#F6D246"
    assert key.startswith(f"orgs/{who.org_id}/branding/logo-")
    assert get_storage().get(key) is not None

    await client.put(url, headers=who.headers, json={**body, "brand_color": "#1E3A8A"})
    await client.delete(f"{url}/logo", headers=who.headers)
    later = await snapshot()
    assert (later["brand_color"], later["logo_key"]) == ("#F6D246", key)
    assert get_storage().get(key) is not None  # the old logo object is kept for re-renders


def test_logo_of_another_tenant_is_never_read() -> None:
    mine, theirs = uuid.uuid4(), uuid.uuid4()
    inv = type(
        "Inv", (), {"org_snapshot": {"logo_key": org_key(theirs, "branding", "logo-x.png")}}
    )()
    assert _logo_bytes(inv, mine) is None


async def test_invoice_preview_renders_unsaved_values_and_stores_nothing(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    o = await signup(client)
    url = f"/api/v1/orgs/{o.org_id}/settings/invoice-preview"
    body = {
        "name": "Preview Co",
        "brand_color": "#1E3A8A",
        "state_code": "29",
        "default_gst_rate_bps": 1800,
    }
    r = await client.post(url, headers=o.headers, json=body)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["cache-control"] == "no-store"
    assert r.content.startswith(b"%PDF")
    # Another colour gives different bytes, so the submitted values are what is rendered.
    other = await client.post(url, headers=o.headers, json={**body, "brand_color": "#F6D246"})
    assert other.content != r.content

    saved = (await client.get(f"/api/v1/orgs/{o.org_id}/settings", headers=o.headers)).json()
    assert saved["brand_color"] is None  # nothing was saved
    async with tenant_session(org_id=o.org_id) as s:
        count = (await s.execute(text("SELECT count(*) FROM invoices"))).scalar_one()
    assert count == 0


async def test_invoice_preview_validates_and_is_for_managers_only(
    client: httpx.AsyncClient,
) -> None:
    o = await signup(client)
    url = f"/api/v1/orgs/{o.org_id}/settings/invoice-preview"
    bad = await client.post(url, headers=o.headers, json={"name": "X", "brand_color": "red"})
    assert bad.status_code == 422
    viewer = await add_member(client, o, "viewer")
    assert (await client.post(url, headers=viewer.headers, json={"name": "X"})).status_code == 403


async def test_draft_preview_renders_without_numbering_or_saving(
    client: httpx.AsyncClient, tenant_session: TenantSession
) -> None:
    who = await signup(client)
    await ready_org(client, who, prefix=None)  # a draft can be previewed before the prefix is set
    inv = await new_invoice(client, who)
    url = f"/api/v1/orgs/{who.org_id}/invoices/{inv['id']}/preview"
    r = await client.get(url, headers=who.headers)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")

    async with tenant_session(org_id=who.org_id) as s:
        row = (
            await s.execute(
                text("SELECT status, number, org_snapshot, pdf_key FROM invoices WHERE id = :i"),
                {"i": inv["id"]},
            )
        ).one()
        counters = (await s.execute(text("SELECT count(*) FROM doc_counters"))).scalar_one()
    assert (row.status, row.number, row.org_snapshot, row.pdf_key) == ("draft", None, None, None)
    assert counters == 0  # no invoice number was consumed


async def test_draft_preview_refuses_issued_and_empty_invoices(client: httpx.AsyncClient) -> None:
    who = await signup(client)
    await ready_org(client, who)
    base_url = f"/api/v1/orgs/{who.org_id}/invoices"
    empty = await new_invoice(client, who, lines=[])
    r = await client.get(f"{base_url}/{empty['id']}/preview", headers=who.headers)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "no_lines")

    inv = await new_invoice(client, who)
    assert (await issue(client, who, inv["id"])).status_code == 200
    r = await client.get(f"{base_url}/{inv['id']}/preview", headers=who.headers)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "invoice_not_draft")
