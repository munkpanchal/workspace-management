import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, cast, func, select

from app.api.deps import TenantContext
from app.domain.numbering import today_ist
from app.domain.receivables import aging_bucket
from app.models.agency import (
    Client,
    CreditNote,
    Invoice,
    Project,
    Retainer,
    v_invoice_balances,
    v_project_financials,
)
from app.schemas.reports import (
    AgingBuckets,
    AgingClient,
    AgingInvoice,
    AgingReport,
    MarginReport,
    MarginTotals,
    ProjectMargin,
    RetainerMrrItem,
    RetainerReport,
    RevenueClientRow,
    RevenueReport,
)
from app.services.common import field_error

MAX_REVENUE_MONTHS = 36
MAX_MARGIN_ROWS = 500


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


def _month_floor(d: date) -> date:
    return d.replace(day=1)


def _next_month(d: date) -> date:
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def _months_between(first: date, last: date) -> list[date]:
    out: list[date] = []
    cur = first
    while cur <= last:
        out.append(cur)
        cur = _next_month(cur)
    return out


async def revenue(
    ctx: TenantContext, from_month: date | None, to_month: date | None, client_id: uuid.UUID | None
) -> RevenueReport:
    last = _month_floor(to_month or today_ist())
    first = _month_floor(from_month) if from_month else None
    if first is None:
        y, m = last.year, last.month - 11
        first = date(y if m > 0 else y - 1, m if m > 0 else m + 12, 1)
    if first > last:
        raise field_error("from_month", "Start month is after the end month")
    months = _months_between(first, last)
    if len(months) > MAX_REVENUE_MONTHS:
        raise field_error("from_month", f"Range is limited to {MAX_REVENUE_MONTHS} months")
    end = _next_month(last)  # exclusive upper bound

    inv_month = cast(func.date_trunc("month", Invoice.issue_date), Date)
    invoiced = (
        select(
            Invoice.client_id.label("client_id"),
            inv_month.label("month"),
            func.sum(Invoice.subtotal_paise).label("amount"),
        )
        .where(
            Invoice.org_id == ctx.org_id,
            Invoice.status == "issued",
            Invoice.issue_date >= first,
            Invoice.issue_date < end,
        )
        .group_by(Invoice.client_id, inv_month)
    )
    cn_month = cast(func.date_trunc("month", CreditNote.issue_date), Date)
    credited = (
        select(
            Invoice.client_id.label("client_id"),
            cn_month.label("month"),
            (-func.sum(CreditNote.taxable_paise)).label("amount"),
        )
        .join(
            Invoice,
            (Invoice.id == CreditNote.invoice_id) & (Invoice.org_id == CreditNote.org_id),
        )
        .where(
            CreditNote.org_id == ctx.org_id,
            CreditNote.issue_date >= first,
            CreditNote.issue_date < end,
        )
        .group_by(Invoice.client_id, cn_month)
    )
    if client_id:
        invoiced = invoiced.where(Invoice.client_id == client_id)
        credited = credited.where(Invoice.client_id == client_id)
    rows = (await ctx.session.execute(invoiced.union_all(credited))).all()

    index = {m: i for i, m in enumerate(months)}
    cells: dict[uuid.UUID, list[int]] = {}
    for r in rows:
        cells.setdefault(r.client_id, [0] * len(months))[index[r.month]] += int(r.amount)
    name_rows = await ctx.session.execute(
        select(Client.id, Client.name).where(
            Client.org_id == ctx.org_id, Client.id.in_(list(cells))
        )
    )
    names = {cid: name for cid, name in name_rows.all()}
    clients = sorted(
        (
            RevenueClientRow(
                client_id=cid, client_name=names[cid], by_month=vals, total_paise=sum(vals)
            )
            for cid, vals in cells.items()
        ),
        key=lambda c: (-c.total_paise, c.client_name.lower()),
    )
    totals = [sum(c.by_month[i] for c in clients) for i in range(len(months))]
    return RevenueReport(
        months=months, clients=clients, totals_by_month=totals, total_paise=sum(totals)
    )


def _pct(margin: int, revenue_paise: int) -> float | None:
    if revenue_paise == 0:
        return None
    return float((Decimal(margin) * 100 / Decimal(revenue_paise)).quantize(Decimal("0.01")))


async def margin(ctx: TenantContext, client_id: uuid.UUID | None) -> MarginReport:
    f = v_project_financials.c
    stmt = (
        select(
            Project.id,
            Project.code,
            Project.name,
            Project.status,
            Project.client_id,
            Client.name.label("client_name"),
            f.revenue_taxable_paise,
            f.cost_paise,
            f.margin_paise,
            f.margin_pct,
        )
        .join(
            v_project_financials,
            (f.project_id == Project.id) & (f.org_id == Project.org_id),
        )
        .join(Client, (Client.id == Project.client_id) & (Client.org_id == Project.org_id))
        .where(Project.org_id == ctx.org_id)
        .order_by(f.revenue_taxable_paise.desc(), Project.code, Project.id)
        .limit(MAX_MARGIN_ROWS)
    )
    if client_id:
        stmt = stmt.where(Project.client_id == client_id)
    rows = (await ctx.session.execute(stmt)).all()
    projects = [
        ProjectMargin(
            project_id=r.id,
            code=r.code,
            name=r.name,
            status=r.status,
            client_id=r.client_id,
            client_name=r.client_name,
            revenue_taxable_paise=r.revenue_taxable_paise,
            cost_paise=r.cost_paise,
            margin_paise=r.margin_paise,
            margin_pct=None if r.margin_pct is None else float(r.margin_pct),
        )
        for r in rows
    ]
    rev = sum(p.revenue_taxable_paise for p in projects)
    cost = sum(p.cost_paise for p in projects)
    totals = MarginTotals(
        revenue_taxable_paise=rev,
        cost_paise=cost,
        margin_paise=rev - cost,
        margin_pct=_pct(rev - cost, rev),
    )
    return MarginReport(totals=totals, projects=projects)


async def retainers(ctx: TenantContext) -> RetainerReport:
    rows = (
        await ctx.session.execute(
            select(
                Retainer.id,
                Retainer.client_id,
                Retainer.title,
                Retainer.monthly_amount_paise,
                Retainer.status,
                Client.name.label("client_name"),
            )
            .join(Client, (Client.id == Retainer.client_id) & (Client.org_id == Retainer.org_id))
            .where(Retainer.org_id == ctx.org_id, Retainer.status.in_(("active", "paused")))
            .order_by(Retainer.monthly_amount_paise.desc(), Retainer.title, Retainer.id)
        )
    ).all()
    active = [r for r in rows if r.status == "active"]
    return RetainerReport(
        mrr_paise=sum(r.monthly_amount_paise for r in active),
        active_count=len(active),
        paused_count=len(rows) - len(active),
        items=[
            RetainerMrrItem(
                retainer_id=r.id,
                client_id=r.client_id,
                client_name=r.client_name,
                title=r.title,
                monthly_amount_paise=r.monthly_amount_paise,
            )
            for r in active
        ],
    )
