import uuid
from datetime import date
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError

from app.api.deps import TenantContext
from app.core.errors import AppError, not_found
from app.domain.numbering import today_ist
from app.domain.retainers import (
    eligible_periods,
    line_description,
    month_start,
    plan_backfill,
)
from app.models.agency import Client, Invoice, Project, Retainer, RetainerPeriod
from app.schemas.common import Page
from app.schemas.invoices import InvoiceCreate, LineIn
from app.schemas.retainers import (
    MissedOut,
    MissedPeriod,
    PeriodOut,
    RetainerCreate,
    RetainerOut,
    RetainerPatch,
)
from app.services import audit, invoices
from app.services.common import escape_like, field_error, order_by, paginate

_AUDIT = (
    "client_id",
    "project_id",
    "title",
    "monthly_amount_paise",
    "gst_rate_bps",
    "sac_code",
    "billing_day",
    "start_date",
    "end_date",
    "status",
    "auto_issue",
)
_SORTS = {
    "title": Retainer.title,
    "created_at": Retainer.created_at,
    "monthly_amount_paise": Retainer.monthly_amount_paise,
    "start_date": Retainer.start_date,
}


def _values(r: Retainer) -> dict[str, Any]:
    return {f: getattr(r, f) for f in _AUDIT}


def _billed_count() -> Any:
    return (
        select(func.count())
        .select_from(RetainerPeriod)
        .where(RetainerPeriod.retainer_id == Retainer.id, RetainerPeriod.invoice_id.is_not(None))
        .correlate(Retainer)
        .scalar_subquery()
    )


def _select() -> Any:
    return select(Retainer, Client.name.label("client_name"), _billed_count().label("billed")).join(
        Client, (Client.id == Retainer.client_id) & (Client.org_id == Retainer.org_id)
    )


def _out(r: Retainer, client_name: str, billed: int) -> RetainerOut:
    return RetainerOut(
        id=r.id,
        client_id=r.client_id,
        client_name=client_name,
        project_id=r.project_id,
        title=r.title,
        monthly_amount_paise=r.monthly_amount_paise,
        gst_rate_bps=r.gst_rate_bps,
        sac_code=r.sac_code,
        billing_day=r.billing_day,
        start_date=r.start_date,
        end_date=r.end_date,
        status=r.status,
        auto_issue=r.auto_issue,
        periods_billed=int(billed),
        created_at=r.created_at,
    )


async def _lock(ctx: TenantContext, retainer_id: uuid.UUID, *, share: bool = False) -> Retainer:
    stmt = select(Retainer).where(Retainer.id == retainer_id, Retainer.org_id == ctx.org_id)
    row = (await ctx.session.execute(stmt.with_for_update(read=share))).scalar_one_or_none()
    if row is None:
        raise not_found()
    return row


async def _out_for(ctx: TenantContext, retainer_id: uuid.UUID) -> RetainerOut:
    row = (
        await ctx.session.execute(
            _select().where(Retainer.id == retainer_id, Retainer.org_id == ctx.org_id)
        )
    ).first()
    if row is None:
        raise not_found()
    return _out(row.Retainer, row.client_name, row.billed)


async def list_retainers(
    ctx: TenantContext,
    *,
    q: str | None,
    client_id: uuid.UUID | None,
    status: str | None,
    sort: str | None,
    page: int,
    limit: int,
) -> Page[RetainerOut]:
    cond: list[Any] = [Retainer.org_id == ctx.org_id]
    if client_id:
        cond.append(Retainer.client_id == client_id)
    if status:
        cond.append(Retainer.status == status)
    if q:
        cond.append(Retainer.title.ilike(f"%{escape_like(q.strip())}%"))
    total = (
        await ctx.session.execute(select(func.count()).select_from(Retainer).where(*cond))
    ).scalar_one()
    rows = (
        await ctx.session.execute(
            paginate(
                _select()
                .where(*cond)
                .order_by(*order_by(sort, _SORTS, "-created_at", Retainer.id)),
                page,
                limit,
            )
        )
    ).all()
    return Page(
        items=[_out(r.Retainer, r.client_name, r.billed) for r in rows],
        total=total,
        page=page,
        limit=limit,
    )


async def get_retainer(ctx: TenantContext, retainer_id: uuid.UUID) -> RetainerOut:
    return await _out_for(ctx, retainer_id)


async def _check_refs(
    ctx: TenantContext, client_id: uuid.UUID, project_id: uuid.UUID | None
) -> Client:
    client = (
        await ctx.session.execute(
            select(Client).where(Client.id == client_id, Client.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if client is None:
        raise field_error("client_id", "Client not found")
    if project_id is not None:
        owned = (
            await ctx.session.execute(
                select(Project.id).where(
                    Project.id == project_id,
                    Project.org_id == ctx.org_id,
                    Project.client_id == client_id,
                )
            )
        ).first()
        if owned is None:
            raise field_error("project_id", "Project not found for this client")
    return client


def _check_dates(start: date, end: date | None) -> None:
    if end is not None and end < start:
        raise field_error("end_date", "End date cannot be before the start date")


async def create_retainer(ctx: TenantContext, body: RetainerCreate) -> RetainerOut:
    _check_dates(body.start_date, body.end_date)
    client = await _check_refs(ctx, body.client_id, body.project_id)
    if client.status == "archived":
        raise field_error("client_id", "This client is archived")
    if client.state_code is None:
        # Invoices need a place of supply, and the scheduler has nobody to ask.
        raise field_error("client_id", "Set the client's state first: it decides the GST split")
    retainer = Retainer(org_id=ctx.org_id, created_by=ctx.user_id, **body.model_dump())
    ctx.session.add(retainer)
    await ctx.session.flush()
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="retainer",
        entity_id=retainer.id,
        action="create",
        changes=audit.snapshot(_values(retainer), _AUDIT, "new"),
    )
    out = await _out_for(ctx, retainer.id)
    await ctx.session.commit()
    return out


async def update_retainer(
    ctx: TenantContext, retainer_id: uuid.UUID, body: RetainerPatch
) -> RetainerOut:
    retainer = await _lock(ctx, retainer_id)
    if retainer.status == "ended":
        raise AppError(409, "retainer_ended", "An ended retainer cannot be edited")
    before = _values(retainer)
    sent = body.model_fields_set
    for field in (
        "project_id",
        "title",
        "monthly_amount_paise",
        "gst_rate_bps",
        "sac_code",
        "billing_day",
        "end_date",
        "auto_issue",
    ):
        value = getattr(body, field)
        if field in sent and (value is not None or field in ("project_id", "sac_code", "end_date")):
            setattr(retainer, field, value)
    if "start_date" in sent and body.start_date and body.start_date != retainer.start_date:
        has_periods = (
            await ctx.session.execute(
                select(RetainerPeriod.id).where(
                    RetainerPeriod.org_id == ctx.org_id, RetainerPeriod.retainer_id == retainer.id
                )
            )
        ).first()
        if has_periods:
            raise field_error("start_date", "The start date cannot change once a month is billed")
        retainer.start_date = body.start_date
    _check_dates(retainer.start_date, retainer.end_date)
    await _check_refs(ctx, retainer.client_id, retainer.project_id)
    await ctx.session.flush()
    changes = audit.diff(before, _values(retainer), _AUDIT)
    if changes:
        audit.record(
            ctx.session,
            org_id=ctx.org_id,
            actor_id=ctx.user_id,
            entity_type="retainer",
            entity_id=retainer.id,
            action="update",
            changes=changes,
        )
    out = await _out_for(ctx, retainer.id)
    await ctx.session.commit()
    return out


async def delete_retainer(ctx: TenantContext, retainer_id: uuid.UUID) -> None:
    retainer = await _lock(ctx, retainer_id)
    used = (
        await ctx.session.execute(
            select(RetainerPeriod.id).where(
                RetainerPeriod.org_id == ctx.org_id, RetainerPeriod.retainer_id == retainer.id
            )
        )
    ).first()
    if used:
        raise AppError(
            409,
            "retainer_has_periods",
            "This retainer has billed or skipped months. End it instead of deleting it.",
        )
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="retainer",
        entity_id=retainer.id,
        action="delete",
        changes=audit.snapshot(_values(retainer), _AUDIT, "old"),
    )
    await ctx.session.delete(retainer)
    try:
        await ctx.session.commit()
    except IntegrityError:
        # An invoice line still points at it (a draft was created in the meantime).
        await ctx.session.rollback()
        raise AppError(409, "retainer_has_periods", "This retainer already has invoices") from None


def _billing_date(period: date, day: int) -> date:
    return period.replace(day=day)


async def _set_status(ctx: TenantContext, retainer_id: uuid.UUID, action: str) -> RetainerOut:
    retainer = await _lock(ctx, retainer_id)
    before = _values(retainer)
    today = today_ist()
    target = {"pause": "paused", "resume": "active", "end": "ended"}[action]
    if retainer.status == target:
        return await _out_for(ctx, retainer_id)  # idempotent
    if retainer.status == "ended":
        raise AppError(409, "retainer_ended", "An ended retainer cannot be changed")
    skipped: list[date] = []
    if action == "pause":
        retainer.paused_on = today
    elif action == "resume":
        # Months that fell due while paused are not billed, so resuming does not send a burst of
        # old invoices. They are recorded as skipped and can be re-opened one by one.
        since = retainer.paused_on or today
        taken = set(
            (
                await ctx.session.execute(
                    select(RetainerPeriod.period_start).where(
                        RetainerPeriod.org_id == ctx.org_id,
                        RetainerPeriod.retainer_id == retainer.id,
                    )
                )
            ).scalars()
        )
        for period in eligible_periods(
            retainer.start_date, retainer.end_date, retainer.billing_day, today
        ):
            if period not in taken and _billing_date(period, retainer.billing_day) >= since:
                skipped.append(period)
        if skipped:
            await ctx.session.execute(
                pg_insert(RetainerPeriod)
                .values(
                    [
                        {"org_id": ctx.org_id, "retainer_id": retainer.id, "period_start": p}
                        for p in skipped
                    ]
                )
                .on_conflict_do_nothing()
            )
        retainer.paused_on = None
    else:
        retainer.paused_on = None
    retainer.status = target
    await ctx.session.flush()
    changes = audit.diff(before, _values(retainer), _AUDIT)
    if skipped:
        changes["skipped_periods"] = {"new": [p.isoformat() for p in skipped]}
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="retainer",
        entity_id=retainer.id,
        action="update",
        changes=changes,
    )
    out = await _out_for(ctx, retainer.id)
    await ctx.session.commit()
    return out


async def pause_retainer(ctx: TenantContext, retainer_id: uuid.UUID) -> RetainerOut:
    return await _set_status(ctx, retainer_id, "pause")


async def resume_retainer(ctx: TenantContext, retainer_id: uuid.UUID) -> RetainerOut:
    return await _set_status(ctx, retainer_id, "resume")


async def end_retainer(ctx: TenantContext, retainer_id: uuid.UUID) -> RetainerOut:
    return await _set_status(ctx, retainer_id, "end")


# --- periods -------------------------------------------------------------------------------


async def _taken(ctx: TenantContext, retainer_id: uuid.UUID) -> dict[date, uuid.UUID | None]:
    rows = (
        await ctx.session.execute(
            select(RetainerPeriod.period_start, RetainerPeriod.invoice_id).where(
                RetainerPeriod.org_id == ctx.org_id, RetainerPeriod.retainer_id == retainer_id
            )
        )
    ).all()
    return {r.period_start: r.invoice_id for r in rows}


def unbilled_plan(
    retainer: Retainer, taken: dict[date, uuid.UUID | None], today: date
) -> tuple[list[date], list[date]]:
    """(to create on the next run, missed) for one retainer. Only active retainers have any."""
    if retainer.status != "active":
        return [], []
    eligible = eligible_periods(retainer.start_date, retainer.end_date, retainer.billing_day, today)
    return plan_backfill(eligible, set(taken))


async def list_periods(ctx: TenantContext, retainer_id: uuid.UUID) -> list[PeriodOut]:
    retainer = await _lock(ctx, retainer_id, share=True)
    taken = await _taken(ctx, retainer.id)
    info = {
        r.id: (r.number, r.status)
        for r in (
            await ctx.session.execute(
                select(Invoice.id, Invoice.number, Invoice.status).where(
                    Invoice.org_id == ctx.org_id,
                    Invoice.id.in_([i for i in taken.values() if i is not None]),
                )
            )
        ).all()
    }
    out = [
        PeriodOut(
            period_start=p,
            state="billed" if inv else "skipped",
            invoice_id=inv,
            invoice_number=info[inv][0] if inv in info else None,
            invoice_status=info[inv][1] if inv in info else None,
        )
        for p, inv in taken.items()
    ]
    due, missed = unbilled_plan(retainer, taken, today_ist())
    out += [PeriodOut(period_start=p, state="due") for p in due]
    out += [PeriodOut(period_start=p, state="missed") for p in missed]
    return sorted(out, key=lambda x: x.period_start, reverse=True)


async def list_missed(ctx: TenantContext) -> MissedOut:
    today = today_ist()
    rows = (
        await ctx.session.execute(
            select(Retainer, Client.name)
            .join(Client, (Client.id == Retainer.client_id) & (Client.org_id == Retainer.org_id))
            .where(Retainer.org_id == ctx.org_id, Retainer.status == "active")
            .order_by(Client.name, Retainer.title, Retainer.id)
        )
    ).all()
    taken_rows = (
        await ctx.session.execute(
            select(RetainerPeriod.retainer_id, RetainerPeriod.period_start).where(
                RetainerPeriod.org_id == ctx.org_id
            )
        )
    ).all()
    taken: dict[uuid.UUID, dict[date, uuid.UUID | None]] = {}
    for rid, period in taken_rows:
        taken.setdefault(rid, {})[period] = None
    items: list[MissedPeriod] = []
    for retainer, client_name in rows:
        _, missed = unbilled_plan(retainer, taken.get(retainer.id, {}), today)
        items += [
            MissedPeriod(
                retainer_id=retainer.id,
                retainer_title=retainer.title,
                client_id=retainer.client_id,
                client_name=client_name,
                period_start=p,
            )
            for p in missed
        ]
    return MissedOut(items=items)


def _check_period(retainer: Retainer, period: date, today: date) -> None:
    last = month_start(retainer.end_date) if retainer.end_date else month_start(today)
    if (
        period.day != 1
        or period < month_start(retainer.start_date)
        or period > min(last, month_start(today))
    ):
        raise field_error("period_start", "Not a billable month for this retainer")


async def bill_period(
    ctx: TenantContext, retainer_id: uuid.UUID, period: date, *, manual: bool
) -> uuid.UUID | None:
    """Create the draft for one month. Returns its id, or None when nothing should be created.

    The unique (retainer, month) row is the guard: only the caller whose insert succeeds creates
    the invoice, so two workers, or a worker and a person, can never both bill a month. The
    caller commits (or rolls back, which also takes the row back out).
    """
    retainer = await _lock(ctx, retainer_id, share=True)
    if not manual and retainer.status != "active":
        return None
    _check_period(retainer, period, today_ist())
    invoice_id = uuid.uuid4()
    claimed = (
        await ctx.session.execute(
            pg_insert(RetainerPeriod)
            .values(
                org_id=ctx.org_id,
                retainer_id=retainer.id,
                period_start=period,
                invoice_id=invoice_id,
            )
            .on_conflict_do_nothing(index_elements=["retainer_id", "period_start"])
            .returning(RetainerPeriod.id)
        )
    ).first()
    if claimed is None:
        return None
    client = (
        await ctx.session.execute(
            select(Client).where(Client.id == retainer.client_id, Client.org_id == ctx.org_id)
        )
    ).scalar_one()
    body = InvoiceCreate(
        client_id=client.id,
        place_of_supply_state_code=client.state_code,
        lines=[
            LineIn(
                project_id=retainer.project_id,
                period_start=period,
                description=line_description(retainer.title, period),
                sac_code=retainer.sac_code,
                quantity=1,
                unit_price_paise=retainer.monthly_amount_paise,
                gst_rate_bps=retainer.gst_rate_bps,
            )
        ],
    )
    await invoices.create_draft(ctx, body, invoice_id=invoice_id, retainer_id=retainer.id)
    return invoice_id


async def bill_now(ctx: TenantContext, retainer_id: uuid.UUID, period: date) -> uuid.UUID:
    """A person bills a month by hand, for example one the scheduler listed as missed."""
    invoice_id = await bill_period(ctx, retainer_id, period, manual=True)
    if invoice_id is None:
        await ctx.session.rollback()
        raise AppError(409, "period_taken", "That month is already billed or skipped")
    await ctx.session.commit()
    return invoice_id


async def skip_period(ctx: TenantContext, retainer_id: uuid.UUID, period: date) -> None:
    retainer = await _lock(ctx, retainer_id, share=True)
    _check_period(retainer, period, today_ist())
    row = (
        await ctx.session.execute(
            pg_insert(RetainerPeriod)
            .values(org_id=ctx.org_id, retainer_id=retainer.id, period_start=period)
            .on_conflict_do_nothing(index_elements=["retainer_id", "period_start"])
            .returning(RetainerPeriod.id)
        )
    ).first()
    if row is None:
        await ctx.session.rollback()
        raise AppError(409, "period_taken", "That month is already billed or skipped")
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="retainer",
        entity_id=retainer.id,
        action="update",
        changes={"skipped_periods": {"new": [period.isoformat()]}},
    )
    await ctx.session.commit()


async def reopen_period(ctx: TenantContext, retainer_id: uuid.UUID, period: date) -> None:
    """Undo a skip. A billed month is freed only by voiding its invoice."""
    retainer = await _lock(ctx, retainer_id, share=True)
    deleted = (
        await ctx.session.execute(
            delete(RetainerPeriod)
            .where(
                RetainerPeriod.org_id == ctx.org_id,
                RetainerPeriod.retainer_id == retainer.id,
                RetainerPeriod.period_start == period,
                RetainerPeriod.invoice_id.is_(None),
            )
            .returning(RetainerPeriod.id)
        )
    ).first()
    if deleted is None:
        await ctx.session.rollback()
        raise not_found()
    audit.record(
        ctx.session,
        org_id=ctx.org_id,
        actor_id=ctx.user_id,
        entity_type="retainer",
        entity_id=retainer.id,
        action="update",
        changes={"reopened_periods": {"new": [period.isoformat()]}},
    )
    await ctx.session.commit()
