import uuid

from sqlalchemy import select

from app.api.deps import TenantContext
from app.domain.numbering import today_ist
from app.domain.receivables import aging_bucket
from app.models.agency import Client, Invoice, v_invoice_balances
from app.schemas.reports import AgingBuckets, AgingClient, AgingInvoice, AgingReport


async def aging(ctx: TenantContext, client_id: uuid.UUID | None) -> AgingReport:
    b = v_invoice_balances.c
    stmt = (
        select(
            b.invoice_id,
            b.client_id,
            b.outstanding_paise,
            b.days_overdue,
            Invoice.number,
            Invoice.due_date,
            Client.name,
        )
        .join(Invoice, (Invoice.id == b.invoice_id) & (Invoice.org_id == b.org_id))
        .join(Client, (Client.id == b.client_id) & (Client.org_id == b.org_id))
        .where(b.org_id == ctx.org_id, b.outstanding_paise > 0)
        .order_by(Client.name, Invoice.due_date, Invoice.id)
    )
    if client_id:
        stmt = stmt.where(b.client_id == client_id)
    rows = (await ctx.session.execute(stmt)).all()

    totals = AgingBuckets()
    by_client: dict[uuid.UUID, AgingClient] = {}
    for r in rows:
        bucket = aging_bucket(r.days_overdue)
        row = by_client.setdefault(
            r.client_id, AgingClient(client_id=r.client_id, client_name=r.name, invoices=[])
        )
        row.invoices.append(
            AgingInvoice(
                invoice_id=r.invoice_id,
                number=r.number,
                due_date=r.due_date,
                outstanding_paise=r.outstanding_paise,
                days_overdue=r.days_overdue,
                bucket=bucket,
            )
        )
        for target in (row, totals):
            setattr(target, bucket, getattr(target, bucket) + r.outstanding_paise)
            target.total += r.outstanding_paise
    return AgingReport(as_of=today_ist(), totals=totals, clients=list(by_client.values()))
