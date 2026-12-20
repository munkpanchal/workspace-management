"""A sample invoice rendered from the settings form, so branding can be judged before saving.

Nothing is stored or numbered. The values come from the request, except the logo, which is the
one already uploaded (uploads are saved immediately, so there is nothing unsaved to preview).
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.api.deps import TenantContext
from app.core.storage import get_storage, key_org
from app.models.agency import Invoice, InvoiceLine, OrgSettings
from app.schemas.settings import SettingsUpdate
from app.services.invoice_pdf import render_invoice_pdf

_CLIENT_STATE = "29"
# (description, SAC, quantity, unit price in paise)
_SAMPLE_LINES = (
    ("Priority support and maintenance", "998313", Decimal(3), 2_200_000),
    ("Server fee and management", "998315", Decimal(3), 250_000),
)


async def render_preview(ctx: TenantContext, body: SettingsUpdate) -> bytes:
    logo_key = (
        await ctx.session.execute(
            select(OrgSettings.logo_key).where(OrgSettings.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    logo = None
    if logo_key and key_org(logo_key) == ctx.org_id:
        logo = get_storage().get(logo_key)

    taxable = [int(qty * price) for _, _, qty, price in _SAMPLE_LINES]
    subtotal = sum(taxable)
    tax = (subtotal * body.default_gst_rate_bps + 5000) // 10000  # half-up, in paise
    intra = (body.state_code or "") == _CLIENT_STATE
    cgst = tax // 2 if intra else 0
    sgst = tax - cgst if intra else 0
    igst = 0 if intra else tax

    today = datetime.now(UTC).date()
    org = {
        "name": body.name,
        "legal_name": body.legal_name,
        "gstin": body.gstin,
        "pan": body.pan,
        "state_code": body.state_code,
        "address": body.address,
        "bank_details": body.bank_details,
        "invoice_footer": body.invoice_footer,
        "brand_color": body.brand_color,
        "website": body.website,
        "contact_phone": body.contact_phone,
        "contact_email": body.contact_email,
        "signatory_name": body.signatory_name,
    }
    inv = Invoice(
        number=f"{body.invoice_prefix or 'INV'}/SAMPLE/00001",
        org_snapshot=org,
        client_snapshot={
            "name": "Sample Client Pvt Ltd",
            "legal_name": None,
            "billing_address": "21 Example Street\nBengaluru, Karnataka",
            "gstin": None,
            "pan": None,
        },
        issued_at=datetime.now(UTC),
        issue_date=today,
        due_date=_plus_days(today, body.default_payment_terms_days),
        place_of_supply_state_code=_CLIENT_STATE,
        reverse_charge=False,
        tax_mode="intra" if intra else "inter",
        notes=None,
        subtotal_paise=subtotal,
        cgst_paise=cgst,
        sgst_paise=sgst,
        igst_paise=igst,
        total_paise=subtotal + tax,
    )
    lines = [
        InvoiceLine(
            line_no=i,
            description=desc,
            sac_code=sac,
            quantity=qty,
            unit_price_paise=price,
            taxable_paise=taxable[i - 1],
            gst_rate_bps=body.default_gst_rate_bps,
        )
        for i, (desc, sac, qty, price) in enumerate(_SAMPLE_LINES, start=1)
    ]
    return render_invoice_pdf(inv, lines, logo)


def _plus_days(d: date, days: int) -> date:
    return d + timedelta(days=days)
