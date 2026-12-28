import base64
import binascii
import uuid
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import delete, func, select, text, tuple_
from sqlalchemy.exc import IntegrityError

from app.api.deps import TenantContext
from app.core.config import get_settings
from app.core.errors import AppError, not_found
from app.core.storage import get_storage, key_org
from app.domain.gst import (
    LineAmounts,
    Totals,
    is_intra_state,
    line_amounts,
    sum_lines,
    valid_place_of_supply,
)
from app.domain.numbering import fy_label, invoice_number, today_ist
from app.models.agency import (
    Client,
    CreditNote,
    DocCounter,
    Invoice,
    InvoiceLine,
    OrgSettings,
    PaymentAllocation,
    Project,
    RetainerPeriod,
    v_invoice_balances,
)
from app.models.tenancy import Organization
from app.schemas.invoices import (
    InvoiceCreate,
    InvoiceOut,
    InvoicePage,
    InvoicePatch,
    InvoiceSummary,
    LineIn,
    LineOut,
    PdfLink,
    SendIn,
)
from app.schemas.projects import MAX_PAISE
from app.services import audit, idempotency
from app.services import logo as logo_image
from app.services.common import escape_like, field_error, field_errors
from app.services.invoice_pdf import render_invoice_pdf
from app.tasks.dispatch import enqueue_render, enqueue_send

_AUDIT = (
    "client_id",
    "status",
    "number",
    "issue_date",
    "due_date",
    "place_of_supply_state_code",
    "tax_mode",
    "reverse_charge",
    "subtotal_paise",
    "cgst_paise",
    "sgst_paise",
    "igst_paise",
    "total_paise",
    "notes",
    "void_reason",
    "line_count",
)


def _values(inv: Invoice, line_count: int) -> dict[str, Any]:
    data = {f: getattr(inv, f) for f in _AUDIT if f != "line_count"}
    data["line_count"] = line_count
    return data


def _not_editable(status: str) -> AppError:
    return AppError(
        409, "invoice_not_editable", f"A {status} invoice cannot be changed. Use a credit note."
    )


async def _lock(ctx: TenantContext, invoice_id: uuid.UUID) -> Invoice:
    inv = (
        await ctx.session.execute(
            select(Invoice)
            .where(Invoice.id == invoice_id, Invoice.org_id == ctx.org_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if inv is None:
        raise not_found()
    return inv


async def _lines(ctx: TenantContext, invoice_id: uuid.UUID) -> list[InvoiceLine]:
    return list(
        (
            await ctx.session.execute(
                select(InvoiceLine)
                .where(InvoiceLine.org_id == ctx.org_id, InvoiceLine.invoice_id == invoice_id)
                .order_by(InvoiceLine.line_no)
            )
        ).scalars()
    )


async def _client(ctx: TenantContext, client_id: uuid.UUID, field: str = "client_id") -> Client:
    client = (
        await ctx.session.execute(
            select(Client).where(Client.id == client_id, Client.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if client is None:
        raise field_error(field, "Client not found")
    return client


async def _org(ctx: TenantContext) -> tuple[Organization, OrgSettings | None]:
    org = (
        await ctx.session.execute(select(Organization).where(Organization.id == ctx.org_id))
    ).scalar_one()
    settings = (
        await ctx.session.execute(select(OrgSettings).where(OrgSettings.org_id == ctx.org_id))
    ).scalar_one_or_none()
    return org, settings


def _out(inv: Invoice, client_name: str, lines: list[InvoiceLine]) -> InvoiceOut:
    return InvoiceOut(
        id=inv.id,
        client_id=inv.client_id,
        client_name=client_name,
        status=inv.status,
        number=inv.number,
        fy_label=inv.fy_label,
        issue_date=inv.issue_date,
        due_date=inv.due_date,
        place_of_supply_state_code=inv.place_of_supply_state_code,
        tax_mode=inv.tax_mode,
        reverse_charge=inv.reverse_charge,
        subtotal_paise=inv.subtotal_paise,
        cgst_paise=inv.cgst_paise,
        sgst_paise=inv.sgst_paise,
        igst_paise=inv.igst_paise,
        total_paise=inv.total_paise,
        notes=inv.notes,
        issued_at=inv.issued_at,
        voided_at=inv.voided_at,
        void_reason=inv.void_reason,
        has_pdf=inv.pdf_key is not None,
        created_at=inv.created_at,
        lines=[LineOut.model_validate(x, from_attributes=True) for x in lines],
    )


async def _build(ctx: TenantContext, inv: Invoice) -> InvoiceOut:
    name = (
        await ctx.session.execute(
            select(Client.name).where(Client.id == inv.client_id, Client.org_id == ctx.org_id)
        )
    ).scalar_one()
    return _out(inv, name, await _lines(ctx, inv.id))


async def _invoice_balance_parts(ctx: TenantContext, inv: Invoice) -> tuple[int, int]:
    """(credited, outstanding) for an invoice the caller has locked."""
    credited = int(
        (
            await ctx.session.execute(
                select(func.coalesce(func.sum(CreditNote.total_paise), 0)).where(
                    CreditNote.org_id == ctx.org_id, CreditNote.invoice_id == inv.id
                )
            )
        ).scalar_one()
    )
    cash, tds = (
        await ctx.session.execute(
            select(
                func.coalesce(func.sum(PaymentAllocation.cash_paise), 0),
                func.coalesce(func.sum(PaymentAllocation.tds_paise), 0),
            ).where(PaymentAllocation.org_id == ctx.org_id, PaymentAllocation.invoice_id == inv.id)
        )
    ).one()
    return credited, int(inv.total_paise - credited - cash - tds)


async def _payment_fields(
    ctx: TenantContext, ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict[str, Any]]:
    """Balances from v_invoice_balances, for roles that may see payment data."""
    if not ids:
        return {}
    b = v_invoice_balances.c
    rows = (
        await ctx.session.execute(
            select(
                b.invoice_id,
                b.credited_paise,
                b.paid_cash_paise,
                b.tds_settled_paise,
                b.outstanding_paise,
                b.payment_status,
                b.days_overdue,
            ).where(b.org_id == ctx.org_id, b.invoice_id.in_(ids))
        )
    ).all()
    return {
        r.invoice_id: {
            "credited_paise": r.credited_paise,
            "paid_cash_paise": r.paid_cash_paise,
            "tds_settled_paise": r.tds_settled_paise,
            "outstanding_paise": r.outstanding_paise,
            "payment_status": r.payment_status,
            "days_overdue": r.days_overdue,
        }
        for r in rows
    }


async def get_invoice(
    ctx: TenantContext, invoice_id: uuid.UUID, include_payments: bool = False
) -> InvoiceOut:
    inv = (
        await ctx.session.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if inv is None:
        raise not_found()
    out = await _build(ctx, inv)
    if include_payments:
        _attach(out, (await _payment_fields(ctx, [inv.id])).get(inv.id))
    return out


def _attach(target: Any, fields: dict[str, Any] | None) -> None:
    """Setting the attributes marks them as set, so exclude_unset keeps them in the response."""
    for name in _PAYMENT_FIELDS:
        setattr(target, name, (fields or {}).get(name))


_PAYMENT_FIELDS = (
    "credited_paise",
    "paid_cash_paise",
    "tds_settled_paise",
    "outstanding_paise",
    "payment_status",
    "days_overdue",
)


def _encode_cursor(created_at: datetime, row_id: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(f"{created_at.isoformat()}|{row_id}".encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        stamp, row_id = raw.split("|")
        return datetime.fromisoformat(stamp), uuid.UUID(row_id)
    except (ValueError, binascii.Error, UnicodeDecodeError):
        raise field_error("cursor", "Invalid cursor") from None


async def list_invoices(
    ctx: TenantContext,
    *,
    status: str | None,
    client_id: uuid.UUID | None,
    issued_from: date | None,
    issued_to: date | None,
    q: str | None,
    payment_status: str | None,
    from_retainer: bool,
    include_payments: bool,
    cursor: str | None,
    limit: int,
) -> InvoicePage:
    cond: list[Any] = [Invoice.org_id == ctx.org_id]
    if status:
        cond.append(Invoice.status == status)
    if client_id:
        cond.append(Invoice.client_id == client_id)
    if issued_from:
        cond.append(Invoice.issue_date >= issued_from)
    if issued_to:
        cond.append(Invoice.issue_date <= issued_to)
    if q:
        cond.append(Invoice.number.ilike(f"%{escape_like(q.strip())}%"))
    if from_retainer:
        cond.append(
            select(RetainerPeriod.id)
            .where(RetainerPeriod.org_id == Invoice.org_id, RetainerPeriod.invoice_id == Invoice.id)
            .exists()
        )
    if cursor:
        stamp, row_id = _decode_cursor(cursor)
        cond.append(tuple_(Invoice.created_at, Invoice.id) < tuple_(stamp, row_id))
    stmt = select(Invoice, Client.name.label("client_name")).join(
        Client, (Client.id == Invoice.client_id) & (Client.org_id == Invoice.org_id)
    )
    if payment_status:
        # Only issued invoices have a payment status, so this also excludes drafts and voids.
        stmt = stmt.join(
            v_invoice_balances,
            (v_invoice_balances.c.invoice_id == Invoice.id)
            & (v_invoice_balances.c.org_id == Invoice.org_id),
        ).where(v_invoice_balances.c.payment_status == payment_status)
    rows = (
        await ctx.session.execute(
            stmt.where(*cond)
            .order_by(Invoice.created_at.desc(), Invoice.id.desc())
            .limit(limit + 1)
        )
    ).all()
    page = rows[:limit]
    items = [
        InvoiceSummary(
            id=i.id,
            client_id=i.client_id,
            client_name=name,
            status=i.status,
            number=i.number,
            issue_date=i.issue_date,
            due_date=i.due_date,
            subtotal_paise=i.subtotal_paise,
            total_paise=i.total_paise,
            created_at=i.created_at,
        )
        for i, name in page
    ]
    if include_payments:
        extra = await _payment_fields(ctx, [i.id for i, _ in page])
        for item in items:
            _attach(item, extra.get(item.id))
    more = len(rows) > limit
    last = page[-1][0] if more else None
    return InvoicePage(
        items=items, next_cursor=_encode_cursor(last.created_at, last.id) if last else None
    )


async def _check_lines(ctx: TenantContext, client_id: uuid.UUID, lines: list[LineIn]) -> None:
    errors: dict[str, str] = {}
    project_ids = {x.project_id for x in lines if x.project_id}
    if project_ids:
        owned = set(
            (
                await ctx.session.execute(
                    select(Project.id).where(
                        Project.org_id == ctx.org_id,
                        Project.client_id == client_id,
                        Project.id.in_(project_ids),
                    )
                )
            ).scalars()
        )
        for i, line in enumerate(lines):
            if line.project_id and line.project_id not in owned:
                errors[f"lines.{i}.project_id"] = "Project not found for this client"
    for i, line in enumerate(lines):
        if line.quantity * line.unit_price_paise > MAX_PAISE:
            errors[f"lines.{i}.unit_price_paise"] = "Line amount is too large"
    if errors:
        raise field_errors(errors)


def _amounts(
    lines: list[LineIn], org_state: str | None, place_of_supply: str
) -> tuple[str | None, list[LineAmounts], Totals]:
    """Without an organization state the supply type is unknown, so no tax is computed."""
    if org_state is None:
        zero = [line_amounts(x.quantity, x.unit_price_paise, 0, intra=True) for x in lines]
        return None, zero, sum_lines(zero)
    intra = is_intra_state(org_state, place_of_supply)
    computed = [
        line_amounts(x.quantity, x.unit_price_paise, x.gst_rate_bps, intra=intra) for x in lines
    ]
    return ("intra" if intra else "inter"), computed, sum_lines(computed)


def _apply_totals(inv: Invoice, mode: str | None, totals: Totals) -> None:
    inv.tax_mode = mode
    inv.subtotal_paise = totals.subtotal_paise
    inv.cgst_paise = totals.cgst_paise
    inv.sgst_paise = totals.sgst_paise
    inv.igst_paise = totals.igst_paise
    inv.total_paise = totals.total_paise


def _retainer_by_period(existing: list[InvoiceLine]) -> dict[date, uuid.UUID]:
    return {x.period_start: x.retainer_id for x in existing if x.period_start and x.retainer_id}


async def _write_lines(
    ctx: TenantContext,
    invoice_id: uuid.UUID,
    lines: list[LineIn],
    amounts: list[LineAmounts],
    retainer_ids: list[uuid.UUID | None] | None = None,
) -> None:
    await ctx.session.execute(
        delete(InvoiceLine).where(
            InvoiceLine.org_id == ctx.org_id, InvoiceLine.invoice_id == invoice_id
        )
    )
    ctx.session.add_all(
        InvoiceLine(
            org_id=ctx.org_id,
            invoice_id=invoice_id,
            line_no=n,
            project_id=line.project_id,
            retainer_id=retainer_ids[n - 1] if retainer_ids else None,
            period_start=line.period_start,
            description=line.description,
            sac_code=line.sac_code,
            quantity=line.quantity,
            unit_price_paise=line.unit_price_paise,
            taxable_paise=amt.taxable_paise,
            gst_rate_bps=line.gst_rate_bps,
            cgst_paise=amt.gst.cgst_paise,
            sgst_paise=amt.gst.sgst_paise,
            igst_paise=amt.gst.igst_paise,
        )
        for n, (line, amt) in enumerate(zip(lines, amounts, strict=True), start=1)
    )
    await ctx.session.flush()


def _as_in(line: InvoiceLine) -> LineIn:
    return LineIn(
        project_id=line.project_id,
        period_start=line.period_start,
        description=line.description,
        sac_code=line.sac_code,
        quantity=line.quantity,
        unit_price_paise=line.unit_price_paise,
        gst_rate_bps=line.gst_rate_bps,
    )


def _place(value: str | None, client: Client) -> str:
    place = value or client.state_code
    if place is None:
        raise field_error(
            "place_of_supply_state_code", "Choose the place of supply: the client has no state"
        )
    if not valid_place_of_supply(place):
        raise field_error("place_of_supply_state_code", "Not a valid GST state code")
    return place


async def create_draft(
    ctx: TenantContext,
    body: InvoiceCreate,
    *,
    invoice_id: uuid.UUID | None = None,
    retainer_id: uuid.UUID | None = None,
) -> Invoice:
    """Adds a draft and its lines to the session without committing. Shared with the scheduler."""
    client = await _client(ctx, body.client_id)
    if client.status == "archived":
        raise field_error("client_id", "This client is archived")
    place = _place(body.place_of_supply_state_code, client)
    await _check_lines(ctx, client.id, body.lines)
    org, _ = await _org(ctx)
    mode, amounts, totals = _amounts(body.lines, org.state_code, place)

    inv = Invoice(
        **({"id": invoice_id} if invoice_id else {}),
        org_id=ctx.org_id,
        client_id=client.id,
        place_of_supply_state_code=place,
        issue_date=body.issue_date,
        due_date=body.due_date,
        reverse_charge=body.reverse_charge,
        notes=body.notes,
        created_by=ctx.user_id,
    )
    _apply_totals(inv, mode, totals)
    ctx.session.add(inv)
    await ctx.session.flush()
    await _write_lines(ctx, inv.id, body.lines, amounts, [retainer_id] * len(body.lines))
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="invoice",
        entity_id=inv.id,
        action="create",
        changes=audit.snapshot(_values(inv, len(body.lines)), _AUDIT, "new"),
    )
    return inv


async def create_invoice(ctx: TenantContext, body: InvoiceCreate) -> InvoiceOut:
    inv = await create_draft(ctx, body)
    out = await _build(ctx, inv)
    await idempotency.commit(ctx, out, 201)
    return out


async def update_invoice(
    ctx: TenantContext, invoice_id: uuid.UUID, body: InvoicePatch
) -> InvoiceOut:
    inv = await _lock(ctx, invoice_id)
    if inv.status != "draft":
        raise _not_editable(inv.status)
    existing = await _lines(ctx, inv.id)
    before = _values(inv, len(existing))
    client = await _client(ctx, inv.client_id)
    sent = body.model_fields_set

    if "place_of_supply_state_code" in sent and body.place_of_supply_state_code:
        inv.place_of_supply_state_code = _place(body.place_of_supply_state_code, client)
    for field in ("issue_date", "due_date", "notes"):
        if field in sent:
            setattr(inv, field, getattr(body, field))
    if "reverse_charge" in sent and body.reverse_charge is not None:
        inv.reverse_charge = body.reverse_charge
    if inv.issue_date and inv.due_date and inv.due_date < inv.issue_date:
        raise field_error("due_date", "Due date cannot be before the issue date")

    lines = body.lines if body.lines is not None else [_as_in(x) for x in existing]
    await _check_lines(ctx, client.id, lines)
    org, _ = await _org(ctx)
    # Recomputed on every save: the place of supply or the organization's state may have changed.
    mode, amounts, totals = _amounts(lines, org.state_code, inv.place_of_supply_state_code)
    _apply_totals(inv, mode, totals)
    # A retainer draft keeps its link on the line that still bills the same period.
    link = _retainer_by_period(existing)
    await _write_lines(
        ctx,
        inv.id,
        lines,
        amounts,
        [link.get(x.period_start) if x.period_start else None for x in lines],
    )
    await ctx.session.flush()
    changes = audit.diff(before, _values(inv, len(lines)), _AUDIT)
    if changes:
        audit.record(
            ctx.session,
            org_id=ctx.org_id,
            actor_id=ctx.user_id,
            entity_type="invoice",
            entity_id=inv.id,
            action="update",
            changes=changes,
        )
    out = await _build(ctx, inv)
    await ctx.session.commit()
    return out


async def delete_invoice(ctx: TenantContext, invoice_id: uuid.UUID) -> None:
    inv = await _lock(ctx, invoice_id)
    if inv.status != "draft":
        raise AppError(
            409,
            "invoice_not_editable",
            f"A {inv.status} invoice cannot be deleted. Its number stays on record.",
        )
    count = len(await _lines(ctx, inv.id))
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="invoice",
        entity_id=inv.id,
        action="delete",
        changes=audit.snapshot(_values(inv, count), _AUDIT, "old"),
    )
    await ctx.session.delete(inv)
    await ctx.session.commit()


async def next_number(ctx: TenantContext, doc_type: str, label: str) -> int:
    await ctx.session.execute(
        text(
            "INSERT INTO doc_counters (org_id, doc_type, fy_label, last_number) "
            "VALUES (:o, :t, :f, 0) ON CONFLICT DO NOTHING"
        ),
        {"o": ctx.org_id, "t": doc_type, "f": label},
    )
    counter = (
        await ctx.session.execute(
            select(DocCounter)
            .where(
                DocCounter.org_id == ctx.org_id,
                DocCounter.doc_type == doc_type,
                DocCounter.fy_label == label,
            )
            .with_for_update()
        )
    ).scalar_one()
    counter.last_number += 1
    await ctx.session.flush()
    return counter.last_number


def _org_snapshot(org: Organization, settings: OrgSettings | None) -> dict[str, Any]:
    return {
        "name": org.name,
        "legal_name": org.legal_name,
        "gstin": org.gstin,
        "pan": org.pan,
        "state_code": org.state_code,
        "address": org.address,
        "bank_details": settings.bank_details if settings else None,
        "invoice_footer": settings.invoice_footer if settings else None,
        # Branding is snapshotted like everything else, so re-issuing a PDF years later looks the
        # same. The logo key is content-addressed and never deleted.
        "brand_color": settings.brand_color if settings else None,
        "logo_key": settings.logo_key if settings else None,
        "website": settings.website if settings else None,
        "contact_phone": settings.contact_phone if settings else None,
        "contact_email": settings.contact_email if settings else None,
        "signatory_name": settings.signatory_name if settings else None,
    }


def _client_snapshot(client: Client) -> dict[str, Any]:
    return {
        "id": str(client.id),
        "name": client.name,
        "legal_name": client.legal_name,
        "gstin": client.gstin,
        "pan": client.pan,
        "state_code": client.state_code,
        "billing_address": client.billing_address,
        "email": client.email,
    }


async def issue_invoice(
    ctx: TenantContext, invoice_id: uuid.UUID, issue_date: date | None
) -> InvoiceOut:
    # Lock order is always invoice, then counter, so concurrent issues cannot deadlock.
    inv = await _lock(ctx, invoice_id)
    if inv.status == "issued":
        return await _build(ctx, inv)  # idempotent: the same invoice, unchanged
    if inv.status != "draft":
        raise _not_editable(inv.status)

    lines = await _lines(ctx, inv.id)
    if not lines:
        raise AppError(422, "no_lines", "Add at least one line before issuing")
    org, settings = await _org(ctx)
    prefix = settings.invoice_prefix if settings else None
    if not prefix or not org.state_code:
        raise AppError(
            422,
            "organization_not_ready",
            "Set the invoice prefix and your organization's state in Settings before issuing",
        )
    client = await _client(ctx, inv.client_id)
    today = today_ist()
    when = issue_date or inv.issue_date or today
    if when > today:
        raise field_error("issue_date", "The issue date cannot be in the future")
    terms = (
        client.payment_terms_days
        if client.payment_terms_days is not None
        else (settings.default_payment_terms_days if settings else 30)
    )
    due = inv.due_date or when + timedelta(days=terms)
    if due < when:
        raise field_error("due_date", "Due date cannot be before the issue date")

    before = _values(inv, len(lines))
    lines_in = [_as_in(x) for x in lines]
    mode, amounts, totals = _amounts(lines_in, org.state_code, inv.place_of_supply_state_code)
    await _write_lines(
        ctx, inv.id, lines_in, amounts, [x.retainer_id for x in lines]
    )  # still a draft here, so allowed
    _apply_totals(inv, mode, totals)

    label = fy_label(when)
    seq = await next_number(ctx, "invoice", label)
    try:
        inv.number = invoice_number(prefix, when, seq)
    except ValueError:
        raise AppError(
            409, "number_overflow", "This financial year's invoice numbers are used up"
        ) from None
    inv.fy_label = label
    inv.issue_date = when
    inv.due_date = due
    inv.org_snapshot = _org_snapshot(org, settings)
    inv.client_snapshot = _client_snapshot(client)
    inv.status = "issued"
    inv.issued_at = func.now()
    try:
        await ctx.session.flush()
    except IntegrityError:
        raise AppError(409, "conflict", "The invoice could not be issued; try again") from None
    await ctx.session.refresh(inv)
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="invoice",
        entity_id=inv.id,
        action="update",
        changes=audit.diff(before, _values(inv, len(lines)), _AUDIT),
    )
    out = await _build(ctx, inv)
    await ctx.session.commit()
    await enqueue_render(ctx.org_id, inv.id)  # after commit: the task must see the issued invoice
    return out


async def void_invoice(ctx: TenantContext, invoice_id: uuid.UUID, reason: str) -> InvoiceOut:
    inv = await _lock(ctx, invoice_id)
    if inv.status == "void":
        return await _build(ctx, inv)
    if inv.status != "issued":
        raise AppError(409, "invoice_not_issued", "Only an issued invoice can be voided")
    activity = (
        await ctx.session.execute(
            select(
                select(func.count())
                .select_from(PaymentAllocation)
                .where(
                    PaymentAllocation.org_id == ctx.org_id, PaymentAllocation.invoice_id == inv.id
                )
                .scalar_subquery(),
                select(func.count())
                .select_from(CreditNote)
                .where(CreditNote.org_id == ctx.org_id, CreditNote.invoice_id == inv.id)
                .scalar_subquery(),
            )
        )
    ).one()
    if any(activity):
        raise AppError(
            409,
            "invoice_has_activity",
            "This invoice has payments or credit notes. Remove the payment allocations first;"
            " an invoice with a credit note cannot be voided.",
        )
    count = len(await _lines(ctx, inv.id))
    before = _values(inv, count)
    # The month can be billed again, on purpose, by the next scheduler run or by hand.
    await ctx.session.execute(
        delete(RetainerPeriod).where(
            RetainerPeriod.org_id == ctx.org_id, RetainerPeriod.invoice_id == inv.id
        )
    )
    inv.status = "void"
    inv.voided_at = func.now()
    inv.void_reason = reason
    await ctx.session.flush()
    await ctx.session.refresh(inv)
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="invoice",
        entity_id=inv.id,
        action="update",
        changes=audit.diff(before, _values(inv, count), _AUDIT),
    )
    out = await _build(ctx, inv)
    await ctx.session.commit()
    return out


def pdf_filename(number: str) -> str:
    return number.replace("/", "-") + ".pdf"


async def pdf_link(ctx: TenantContext, invoice_id: uuid.UUID) -> PdfLink:
    inv = (
        await ctx.session.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if inv is None:
        raise not_found()
    if inv.status == "draft" or inv.number is None:
        raise AppError(409, "invoice_not_issued", "Issue the invoice to get its PDF")
    if inv.pdf_key is None:
        await enqueue_render(ctx.org_id, inv.id)  # covers a render that failed or never ran
        return PdfLink(status="pending")
    if key_org(inv.pdf_key) != ctx.org_id:
        raise not_found()
    ttl = get_settings().download_url_ttl_seconds
    return PdfLink(
        status="ready",
        url=get_storage().download_url(inv.pdf_key, pdf_filename(inv.number), ttl),
        expires_in=ttl,
    )


async def send_invoice(ctx: TenantContext, invoice_id: uuid.UUID, body: SendIn) -> None:
    inv = (
        await ctx.session.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if inv is None:
        raise not_found()
    if inv.status != "issued":
        raise AppError(409, "invoice_not_issued", "Only an issued invoice can be sent")
    if not get_settings().smtp_host:
        raise AppError(503, "mail_not_configured", "Email is not configured on this server")
    await enqueue_send(ctx.org_id, inv.id, [str(x) for x in body.to], body.message)


async def preview_draft(ctx: TenantContext, invoice_id: uuid.UUID) -> bytes:
    """Render a draft as it would look if issued now. Read-only: nothing is numbered or saved.

    Amounts are recomputed the way `issue_invoice` does. The copies below are never added to the
    session, so none of this can be flushed.
    """
    inv = (
        await ctx.session.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if inv is None:
        raise not_found()
    if inv.status != "draft":
        raise AppError(409, "invoice_not_draft", "Only a draft can be previewed; open its PDF")
    lines = await _lines(ctx, inv.id)
    if not lines:
        raise AppError(422, "no_lines", "Add at least one line to preview the invoice")
    org, settings = await _org(ctx)
    if not org.state_code:
        raise AppError(
            422,
            "organization_not_ready",
            "Set your organization's state in Settings to preview the invoice",
        )
    client = await _client(ctx, inv.client_id)

    mode, amounts, totals = _amounts(
        [_as_in(x) for x in lines], org.state_code, inv.place_of_supply_state_code
    )
    when = inv.issue_date or today_ist()
    terms = (
        client.payment_terms_days
        if client.payment_terms_days is not None
        else (settings.default_payment_terms_days if settings else 30)
    )
    shown = Invoice(
        number="DRAFT",
        org_snapshot=_org_snapshot(org, settings),
        client_snapshot=_client_snapshot(client),
        issued_at=datetime.now().astimezone(),
        issue_date=when,
        due_date=inv.due_date or when + timedelta(days=terms),
        place_of_supply_state_code=inv.place_of_supply_state_code,
        reverse_charge=inv.reverse_charge,
        tax_mode=mode,
        notes=inv.notes,
        subtotal_paise=totals.subtotal_paise,
        cgst_paise=totals.cgst_paise,
        sgst_paise=totals.sgst_paise,
        igst_paise=totals.igst_paise,
        total_paise=totals.total_paise,
    )
    rows = [
        InvoiceLine(
            line_no=x.line_no,
            description=x.description,
            sac_code=x.sac_code,
            quantity=x.quantity,
            unit_price_paise=x.unit_price_paise,
            taxable_paise=a.taxable_paise,
            gst_rate_bps=x.gst_rate_bps,
        )
        for x, a in zip(lines, amounts, strict=True)
    ]
    logo = logo_image.stored(settings.logo_key if settings else None, ctx.org_id)
    return render_invoice_pdf(shown, rows, logo, draft=True)
