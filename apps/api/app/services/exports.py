import csv
import io
from collections.abc import AsyncIterator, Callable, Sequence
from datetime import date
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantContext
from app.models.agency import (
    Client,
    Invoice,
    Payment,
    PaymentAllocation,
    v_invoice_balances,
)

Stmt = Select[*tuple[Any, ...]]
BOM = "\ufeff"
PARTITION = 500

# The spec lists = + - @. A leading tab or carriage return is also read as a formula start by
# Excel and Sheets, so those are neutralized the same way.
_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")


def text_cell(value: str | None) -> str:
    """Text for a spreadsheet: a cell that could run as a formula gets a leading single quote."""
    if not value:
        return ""
    return "'" + value if value.startswith(_FORMULA_STARTS) else value


def rupees(paise: int | None) -> str:
    """Integer paise as a plain decimal rupee amount. Integer math only, so no float drift."""
    if paise is None:
        return ""
    sign = "-" if paise < 0 else ""
    whole, frac = divmod(abs(paise), 100)
    return f"{sign}{whole}.{frac:02d}"


def _line(cells: Sequence[object]) -> bytes:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\r\n").writerow(cells)
    return buf.getvalue().encode()


async def stream_csv(
    session: AsyncSession,
    header: Sequence[str],
    stmt: Stmt,
    to_row: Callable[[Any], Sequence[object]],
) -> AsyncIterator[bytes]:
    """Header first, then rows in partitions from a server-side cursor, so memory stays flat.

    The session is the request's tenant session: the cursor reads inside the transaction that
    carries the org context, so RLS applies for the whole stream.
    """
    yield BOM.encode() + _line(header)
    result = await session.stream(stmt)
    async for rows in result.partitions(PARTITION):
        yield b"".join(_line(to_row(r)) for r in rows)


INVOICE_HEADER = (
    "number",
    "status",
    "client",
    "issue_date",
    "due_date",
    "place_of_supply",
    "taxable_inr",
    "cgst_inr",
    "sgst_inr",
    "igst_inr",
    "total_inr",
    "credited_inr",
    "paid_inr",
    "tds_inr",
    "outstanding_inr",
    "payment_status",
    "days_overdue",
    "void_reason",
)


def invoices_query(
    ctx: TenantContext,
    *,
    status: str | None,
    client_id: Any,
    issued_from: date | None,
    issued_to: date | None,
) -> Stmt:
    b = v_invoice_balances.c
    stmt = (
        select(
            Invoice,
            Client.name.label("client_name"),
            b.credited_paise,
            b.paid_cash_paise,
            b.tds_settled_paise,
            b.outstanding_paise,
            b.payment_status,
            b.days_overdue,
        )
        .join(Client, (Client.id == Invoice.client_id) & (Client.org_id == Invoice.org_id))
        .outerjoin(
            v_invoice_balances,
            (b.invoice_id == Invoice.id) & (b.org_id == Invoice.org_id),
        )
        .where(Invoice.org_id == ctx.org_id)
        .order_by(Invoice.created_at, Invoice.id)
    )
    if status:
        stmt = stmt.where(Invoice.status == status)
    if client_id:
        stmt = stmt.where(Invoice.client_id == client_id)
    if issued_from:
        stmt = stmt.where(Invoice.issue_date >= issued_from)
    if issued_to:
        stmt = stmt.where(Invoice.issue_date <= issued_to)
    return stmt


def invoice_row(r: Any) -> list[object]:
    i: Invoice = r.Invoice
    return [
        text_cell(i.number),
        i.status,
        text_cell(r.client_name),
        i.issue_date or "",
        i.due_date or "",
        i.place_of_supply_state_code,
        rupees(i.subtotal_paise),
        rupees(i.cgst_paise),
        rupees(i.sgst_paise),
        rupees(i.igst_paise),
        rupees(i.total_paise),
        # Drafts and voids have no balance row, so these stay blank rather than showing zeros.
        rupees(r.credited_paise),
        rupees(r.paid_cash_paise),
        rupees(r.tds_settled_paise),
        rupees(r.outstanding_paise),
        r.payment_status or "",
        "" if r.days_overdue is None else r.days_overdue,
        text_cell(i.void_reason),
    ]


PAYMENT_HEADER = (
    "received_on",
    "client",
    "method",
    "reference",
    "amount_inr",
    "allocated_cash_inr",
    "tds_inr",
    "unallocated_inr",
    "notes",
)


def payments_query(
    ctx: TenantContext, *, client_id: Any, received_from: date | None, received_to: date | None
) -> Stmt:
    alloc = (
        select(
            PaymentAllocation.payment_id.label("payment_id"),
            func.sum(PaymentAllocation.cash_paise).label("cash"),
            func.sum(PaymentAllocation.tds_paise).label("tds"),
        )
        .where(PaymentAllocation.org_id == ctx.org_id)
        .group_by(PaymentAllocation.payment_id)
        .subquery()
    )
    stmt = (
        select(Payment, Client.name.label("client_name"), alloc.c.cash, alloc.c.tds)
        .join(Client, (Client.id == Payment.client_id) & (Client.org_id == Payment.org_id))
        .outerjoin(alloc, alloc.c.payment_id == Payment.id)
        .where(Payment.org_id == ctx.org_id)
        .order_by(Payment.received_on, Payment.created_at, Payment.id)
    )
    if client_id:
        stmt = stmt.where(Payment.client_id == client_id)
    if received_from:
        stmt = stmt.where(Payment.received_on >= received_from)
    if received_to:
        stmt = stmt.where(Payment.received_on <= received_to)
    return stmt


def payment_row(r: Any) -> list[object]:
    p: Payment = r.Payment
    cash = int(r.cash or 0)
    return [
        p.received_on,
        text_cell(r.client_name),
        p.method,
        text_cell(p.reference),
        rupees(p.amount_paise),
        rupees(cash),
        rupees(int(r.tds or 0)),
        rupees(p.amount_paise - cash),
        text_cell(p.notes),
    ]


CLIENT_HEADER = (
    "name",
    "legal_name",
    "status",
    "gstin",
    "pan",
    "state_code",
    "email",
    "billing_address",
    "payment_terms_days",
    "default_tds_section",
    "default_tds_rate_percent",
)


def clients_query(ctx: TenantContext, *, status: str | None) -> Stmt:
    stmt = select(Client).where(Client.org_id == ctx.org_id).order_by(Client.name, Client.id)
    if status:
        stmt = stmt.where(Client.status == status)
    return stmt


def client_row(r: Any) -> list[object]:
    c: Client = r.Client
    rate = "" if c.default_tds_rate_bps is None else f"{c.default_tds_rate_bps / 100:g}"
    return [
        text_cell(c.name),
        text_cell(c.legal_name),
        c.status,
        text_cell(c.gstin),
        text_cell(c.pan),
        c.state_code or "",
        text_cell(c.email),
        text_cell(c.billing_address),
        "" if c.payment_terms_days is None else c.payment_terms_days,
        text_cell(c.default_tds_section),
        rate,
    ]
