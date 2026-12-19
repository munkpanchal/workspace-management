import uuid
from typing import Any

from sqlalchemy import select

from app.api.deps import TenantContext
from app.core.errors import AppError, not_found
from app.domain.gst import gst_split
from app.domain.numbering import credit_note_number, fy_label, today_ist
from app.models.agency import CreditNote, Invoice, OrgSettings, Project
from app.schemas.payments import CreditNoteCreate, CreditNoteOut
from app.services import audit
from app.services.common import field_error
from app.services.invoices import _invoice_balance_parts, next_number

_AUDIT = (
    "invoice_id",
    "project_id",
    "number",
    "issue_date",
    "reason",
    "gst_rate_bps",
    "taxable_paise",
    "cgst_paise",
    "sgst_paise",
    "igst_paise",
    "total_paise",
)


def _out(n: CreditNote) -> CreditNoteOut:
    return CreditNoteOut.model_validate(n, from_attributes=True)


async def list_credit_notes(ctx: TenantContext, invoice_id: uuid.UUID) -> list[CreditNoteOut]:
    exists = (
        await ctx.session.execute(
            select(Invoice.id).where(Invoice.id == invoice_id, Invoice.org_id == ctx.org_id)
        )
    ).first()
    if exists is None:
        raise not_found()
    rows = (
        await ctx.session.execute(
            select(CreditNote)
            .where(CreditNote.org_id == ctx.org_id, CreditNote.invoice_id == invoice_id)
            .order_by(CreditNote.created_at, CreditNote.id)
        )
    ).scalars()
    return [_out(n) for n in rows]


async def create_credit_note(
    ctx: TenantContext, invoice_id: uuid.UUID, body: CreditNoteCreate
) -> CreditNoteOut:
    # Lock order is invoice, then counter, the same as issuing an invoice.
    invoice = (
        await ctx.session.execute(
            select(Invoice)
            .where(Invoice.id == invoice_id, Invoice.org_id == ctx.org_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if invoice is None:
        raise not_found()
    if invoice.status != "issued" or invoice.tax_mode is None or invoice.issue_date is None:
        raise AppError(
            409, "invoice_not_issued", "Credit notes can only be raised on an issued invoice"
        )

    if body.project_id is not None:
        owned = (
            await ctx.session.execute(
                select(Project.id).where(
                    Project.id == body.project_id,
                    Project.org_id == ctx.org_id,
                    Project.client_id == invoice.client_id,
                )
            )
        ).first()
        if owned is None:
            raise field_error("project_id", "Project not found for this client")

    today = today_ist()
    when = body.issue_date or today
    if when > today:
        raise field_error("issue_date", "The issue date cannot be in the future")
    if when < invoice.issue_date:
        raise field_error("issue_date", "A credit note cannot predate its invoice")

    prefix = (
        await ctx.session.execute(
            select(OrgSettings.invoice_prefix).where(OrgSettings.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if not prefix:
        raise AppError(422, "organization_not_ready", "Set the invoice prefix in Settings first")

    gst = gst_split(body.taxable_paise, body.gst_rate_bps, intra=invoice.tax_mode == "intra")
    total = body.taxable_paise + gst.total_paise
    credited, owed = await _invoice_balance_parts(ctx, invoice)
    if credited + total > invoice.total_paise:
        raise AppError(
            409,
            "credit_exceeds_invoice",
            "The credit notes for this invoice would add up to more than the invoice total",
        )
    # Stricter than the invoice total alone: a credit larger than what is still owed would leave
    # the invoice overpaid, which breaks the balance and aging figures. Remove or reduce the
    # payment allocation first, or record the refund outside the invoice.
    if total > owed:
        raise AppError(
            409,
            "credit_exceeds_outstanding",
            f"Only {owed} paise is still outstanding on this invoice, less than this credit",
        )

    label = fy_label(when)
    seq = await next_number(ctx, "credit_note", label)
    try:
        number = credit_note_number(prefix, when, seq)
    except ValueError:
        raise AppError(
            409, "number_overflow", "This financial year's credit note numbers are used up"
        ) from None
    note = CreditNote(
        org_id=ctx.org_id,
        invoice_id=invoice.id,
        project_id=body.project_id,
        number=number,
        fy_label=label,
        issue_date=when,
        reason=body.reason,
        gst_rate_bps=body.gst_rate_bps,
        taxable_paise=body.taxable_paise,
        cgst_paise=gst.cgst_paise,
        sgst_paise=gst.sgst_paise,
        igst_paise=gst.igst_paise,
        total_paise=total,
        created_by=ctx.user_id,
    )
    ctx.session.add(note)
    await ctx.session.flush()
    values: dict[str, Any] = {f: getattr(note, f) for f in _AUDIT}
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="credit_note",
        entity_id=note.id,
        action="create",
        changes=audit.snapshot(values, _AUDIT, "new"),
    )
    out = _out(note)
    await ctx.session.commit()
    return out
