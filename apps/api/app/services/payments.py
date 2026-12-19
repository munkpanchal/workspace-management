import base64
import binascii
import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import delete, func, select, tuple_

from app.api.deps import TenantContext
from app.core.errors import AppError, not_found
from app.domain.numbering import today_ist
from app.models.agency import (
    Client,
    CreditNote,
    Invoice,
    Payment,
    PaymentAllocation,
    v_invoice_balances,
)
from app.schemas.payments import (
    AllocationIn,
    AllocationOut,
    ClientSummary,
    PaymentCreate,
    PaymentOut,
    PaymentPage,
    PaymentSummary,
)
from app.services import audit, idempotency
from app.services.common import field_error, field_errors

_PAYMENT_AUDIT = ("client_id", "received_on", "method", "reference", "amount_paise", "notes")
_ALLOC_AUDIT = ("payment_id", "invoice_id", "cash_paise", "tds_paise")


def _over(message: str) -> AppError:
    return AppError(409, "over_allocated", message)


async def _lock_payment(ctx: TenantContext, payment_id: uuid.UUID) -> Payment:
    payment = (
        await ctx.session.execute(
            select(Payment)
            .where(Payment.id == payment_id, Payment.org_id == ctx.org_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if payment is None:
        raise not_found()
    return payment


async def _cash_applied(ctx: TenantContext, payment_id: uuid.UUID) -> int:
    return int(
        (
            await ctx.session.execute(
                select(func.coalesce(func.sum(PaymentAllocation.cash_paise), 0)).where(
                    PaymentAllocation.org_id == ctx.org_id,
                    PaymentAllocation.payment_id == payment_id,
                )
            )
        ).scalar_one()
    )


async def _invoice_outstanding(ctx: TenantContext, invoice: Invoice) -> int:
    """Read under the invoice's row lock: every writer that can lower it takes that lock."""
    credited = (
        await ctx.session.execute(
            select(func.coalesce(func.sum(CreditNote.total_paise), 0)).where(
                CreditNote.org_id == ctx.org_id, CreditNote.invoice_id == invoice.id
            )
        )
    ).scalar_one()
    cash, tds = (
        await ctx.session.execute(
            select(
                func.coalesce(func.sum(PaymentAllocation.cash_paise), 0),
                func.coalesce(func.sum(PaymentAllocation.tds_paise), 0),
            ).where(
                PaymentAllocation.org_id == ctx.org_id, PaymentAllocation.invoice_id == invoice.id
            )
        )
    ).one()
    return int(invoice.total_paise - credited - cash - tds)


async def _allocate(
    ctx: TenantContext, payment: Payment, a: AllocationIn, field: str
) -> PaymentAllocation:
    """The caller holds the payment's lock. Takes the invoice's lock, then checks both limits."""
    invoice = (
        await ctx.session.execute(
            select(Invoice)
            .where(Invoice.id == a.invoice_id, Invoice.org_id == ctx.org_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if invoice is None:
        raise field_error(f"{field}invoice_id", "Invoice not found")
    if invoice.client_id != payment.client_id:
        raise field_error(f"{field}invoice_id", "This invoice belongs to a different client")
    if invoice.status != "issued":
        raise field_error(f"{field}invoice_id", "Only an issued invoice can receive a payment")

    existing = (
        await ctx.session.execute(
            select(PaymentAllocation.id).where(
                PaymentAllocation.payment_id == payment.id,
                PaymentAllocation.invoice_id == invoice.id,
            )
        )
    ).first()
    if existing is not None:
        raise AppError(
            409,
            "allocation_exists",
            "This payment is already applied to that invoice. Remove it first to change it.",
        )
    owed = await _invoice_outstanding(ctx, invoice)
    if a.cash_paise + a.tds_paise > owed:
        raise _over(f"That is more than the {owed} paise outstanding on the invoice")
    room = payment.amount_paise - await _cash_applied(ctx, payment.id)
    if a.cash_paise > room:
        raise _over(f"That is more cash than the {room} paise left unapplied on this payment")

    row = PaymentAllocation(
        org_id=ctx.org_id,
        payment_id=payment.id,
        invoice_id=invoice.id,
        client_id=payment.client_id,
        cash_paise=a.cash_paise,
        tds_paise=a.tds_paise,
        created_by=ctx.user_id,
    )
    ctx.session.add(row)
    await ctx.session.flush()
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="payment_allocation",
        entity_id=row.id,
        action="create",
        changes=audit.snapshot(_values(row, _ALLOC_AUDIT), _ALLOC_AUDIT, "new"),
    )
    return row


def _values(obj: object, fields: tuple[str, ...]) -> dict[str, Any]:
    return {f: getattr(obj, f) for f in fields}


async def _build(ctx: TenantContext, payment: Payment) -> PaymentOut:
    name = (
        await ctx.session.execute(
            select(Client.name).where(Client.id == payment.client_id, Client.org_id == ctx.org_id)
        )
    ).scalar_one()
    rows = (
        await ctx.session.execute(
            select(PaymentAllocation, Invoice.number)
            .join(
                Invoice,
                (Invoice.id == PaymentAllocation.invoice_id)
                & (Invoice.org_id == PaymentAllocation.org_id),
            )
            .where(
                PaymentAllocation.org_id == ctx.org_id, PaymentAllocation.payment_id == payment.id
            )
            .order_by(PaymentAllocation.created_at, PaymentAllocation.id)
        )
    ).all()
    allocated = sum(a.cash_paise for a, _ in rows)
    return PaymentOut(
        id=payment.id,
        client_id=payment.client_id,
        client_name=name,
        received_on=payment.received_on,
        method=payment.method,
        reference=payment.reference,
        amount_paise=payment.amount_paise,
        allocated_paise=allocated,
        unapplied_paise=payment.amount_paise - allocated,
        created_at=payment.created_at,
        notes=payment.notes,
        allocations=[
            AllocationOut(
                id=a.id,
                invoice_id=a.invoice_id,
                invoice_number=number,
                cash_paise=a.cash_paise,
                tds_paise=a.tds_paise,
                created_at=a.created_at,
            )
            for a, number in rows
        ],
    )


async def create_payment(ctx: TenantContext, body: PaymentCreate) -> PaymentOut:
    errors: dict[str, str] = {}
    client = (
        await ctx.session.execute(
            select(Client).where(Client.id == body.client_id, Client.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if client is None:
        errors["client_id"] = "Client not found"
    if body.received_on > today_ist():
        errors["received_on"] = "The payment date cannot be in the future"
    ids = [a.invoice_id for a in body.allocations]
    if len(set(ids)) != len(ids):
        errors["allocations"] = "Each invoice can appear once"
    if sum(a.cash_paise for a in body.allocations) > body.amount_paise:
        errors["allocations"] = "The cash applied is more than the payment amount"
    if errors:
        raise field_errors(errors)

    payment = Payment(
        org_id=ctx.org_id,
        client_id=body.client_id,
        received_on=body.received_on,
        method=body.method,
        reference=body.reference,
        amount_paise=body.amount_paise,
        notes=body.notes,
        created_by=ctx.user_id,
    )
    ctx.session.add(payment)
    await ctx.session.flush()
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="payment",
        entity_id=payment.id,
        action="create",
        changes=audit.snapshot(_values(payment, _PAYMENT_AUDIT), _PAYMENT_AUDIT, "new"),
    )
    # Invoices are locked in id order, so two payments touching the same invoices cannot deadlock.
    for n, a in sorted(enumerate(body.allocations), key=lambda t: t[1].invoice_id.int):
        await _allocate(ctx, payment, a, f"allocations.{n}.")
    out = await _build(ctx, payment)
    await idempotency.commit(ctx, out, 201)
    return out


async def add_allocation(
    ctx: TenantContext, payment_id: uuid.UUID, body: AllocationIn
) -> PaymentOut:
    payment = await _lock_payment(ctx, payment_id)
    await _allocate(ctx, payment, body, "")
    out = await _build(ctx, payment)
    await ctx.session.commit()
    return out


async def delete_allocation(
    ctx: TenantContext, payment_id: uuid.UUID, allocation_id: uuid.UUID
) -> None:
    await _lock_payment(ctx, payment_id)
    row = (
        await ctx.session.execute(
            select(PaymentAllocation).where(
                PaymentAllocation.id == allocation_id,
                PaymentAllocation.payment_id == payment_id,
                PaymentAllocation.org_id == ctx.org_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise not_found()
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="payment_allocation",
        entity_id=row.id,
        action="delete",
        changes=audit.snapshot(_values(row, _ALLOC_AUDIT), _ALLOC_AUDIT, "old"),
    )
    await ctx.session.delete(row)
    await ctx.session.commit()


async def delete_payment(ctx: TenantContext, payment_id: uuid.UUID) -> None:
    payment = await _lock_payment(ctx, payment_id)
    allocations = (
        await ctx.session.execute(
            select(PaymentAllocation).where(
                PaymentAllocation.org_id == ctx.org_id, PaymentAllocation.payment_id == payment.id
            )
        )
    ).scalars()
    for row in allocations:
        audit.record(
            ctx.session,
            org_id=ctx.org_id,
            actor_id=ctx.user_id,
            entity_type="payment_allocation",
            entity_id=row.id,
            action="delete",
            changes=audit.snapshot(_values(row, _ALLOC_AUDIT), _ALLOC_AUDIT, "old"),
        )
    await ctx.session.execute(
        delete(PaymentAllocation).where(
            PaymentAllocation.org_id == ctx.org_id, PaymentAllocation.payment_id == payment.id
        )
    )
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="payment",
        entity_id=payment.id,
        action="delete",
        changes=audit.snapshot(_values(payment, _PAYMENT_AUDIT), _PAYMENT_AUDIT, "old"),
    )
    await ctx.session.delete(payment)
    await ctx.session.commit()


async def get_payment(ctx: TenantContext, payment_id: uuid.UUID) -> PaymentOut:
    payment = (
        await ctx.session.execute(
            select(Payment).where(Payment.id == payment_id, Payment.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if payment is None:
        raise not_found()
    return await _build(ctx, payment)


def _encode_cursor(created_at: datetime, row_id: uuid.UUID) -> str:
    return base64.urlsafe_b64encode(f"{created_at.isoformat()}|{row_id}".encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        stamp, row_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        return datetime.fromisoformat(stamp), uuid.UUID(row_id)
    except (ValueError, binascii.Error, UnicodeDecodeError):
        raise field_error("cursor", "Invalid cursor") from None


async def list_payments(
    ctx: TenantContext,
    *,
    client_id: uuid.UUID | None,
    received_from: date | None,
    received_to: date | None,
    cursor: str | None,
    limit: int,
) -> PaymentPage:
    applied = (
        select(
            PaymentAllocation.payment_id.label("pid"),
            func.sum(PaymentAllocation.cash_paise).label("cash"),
        )
        .where(PaymentAllocation.org_id == ctx.org_id)
        .group_by(PaymentAllocation.payment_id)
        .subquery()
    )
    cond: list[Any] = [Payment.org_id == ctx.org_id]
    if client_id:
        cond.append(Payment.client_id == client_id)
    if received_from:
        cond.append(Payment.received_on >= received_from)
    if received_to:
        cond.append(Payment.received_on <= received_to)
    if cursor:
        stamp, row_id = _decode_cursor(cursor)
        cond.append(tuple_(Payment.created_at, Payment.id) < tuple_(stamp, row_id))
    rows = (
        await ctx.session.execute(
            select(Payment, Client.name, func.coalesce(applied.c.cash, 0))
            .join(Client, (Client.id == Payment.client_id) & (Client.org_id == Payment.org_id))
            .outerjoin(applied, applied.c.pid == Payment.id)
            .where(*cond)
            .order_by(Payment.created_at.desc(), Payment.id.desc())
            .limit(limit + 1)
        )
    ).all()
    page = rows[:limit]
    items = [
        PaymentSummary(
            id=p.id,
            client_id=p.client_id,
            client_name=name,
            received_on=p.received_on,
            method=p.method,
            reference=p.reference,
            amount_paise=p.amount_paise,
            allocated_paise=int(cash),
            unapplied_paise=p.amount_paise - int(cash),
            created_at=p.created_at,
        )
        for p, name, cash in page
    ]
    last = page[-1][0] if len(rows) > limit else None
    return PaymentPage(
        items=items, next_cursor=_encode_cursor(last.created_at, last.id) if last else None
    )


async def client_summary(ctx: TenantContext, client_id: uuid.UUID) -> ClientSummary:
    exists = (
        await ctx.session.execute(
            select(Client.id).where(Client.id == client_id, Client.org_id == ctx.org_id)
        )
    ).first()
    if exists is None:
        raise not_found()
    b = v_invoice_balances.c
    billed, credited, cash, tds, owed = (
        await ctx.session.execute(
            select(
                func.coalesce(func.sum(b.total_paise), 0),
                func.coalesce(func.sum(b.credited_paise), 0),
                func.coalesce(func.sum(b.paid_cash_paise), 0),
                func.coalesce(func.sum(b.tds_settled_paise), 0),
                func.coalesce(func.sum(b.outstanding_paise), 0),
            ).where(b.org_id == ctx.org_id, b.client_id == client_id)
        )
    ).one()
    received = (
        await ctx.session.execute(
            select(func.coalesce(func.sum(Payment.amount_paise), 0)).where(
                Payment.org_id == ctx.org_id, Payment.client_id == client_id
            )
        )
    ).scalar_one()
    return ClientSummary(
        billed_paise=int(billed),
        credited_paise=int(credited),
        paid_cash_paise=int(cash),
        tds_settled_paise=int(tds),
        outstanding_paise=int(owed),
        unapplied_paise=int(received) - int(cash),
    )
