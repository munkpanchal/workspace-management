"""The daily billing run. Plain coroutines so tests can drive it with a fixed date."""

import logging
import uuid
from collections.abc import AsyncIterator, Collection
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import TenantContext
from app.core.errors import AppError
from app.domain.numbering import today_ist
from app.models.agency import Retainer
from app.services import invoices, retainers

log = logging.getLogger(__name__)


@dataclass
class BillingSummary:
    created: list[uuid.UUID] = field(default_factory=list)
    issued: int = 0
    failed: int = 0
    missed: int = 0


@asynccontextmanager
async def _tenant(
    sessions: async_sessionmaker[AsyncSession], org_id: uuid.UUID
) -> AsyncIterator[AsyncSession]:
    """One session, one transaction, scoped to one tenant: set_config is transaction-local."""
    async with sessions() as session:
        await session.execute(
            text("SELECT set_config('app.current_org', :v, true)"), {"v": str(org_id)}
        )
        yield session


def _ctx(session: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID) -> TenantContext:
    return TenantContext(session=session, user_id=user_id, org_id=org_id, role="system")


async def run_billing(
    sessions: async_sessionmaker[AsyncSession],
    today: date | None = None,
    only_orgs: Collection[uuid.UUID] | None = None,
) -> BillingSummary:
    """Draft the invoices that are due. Safe to run twice, concurrently or after a crash.

    `only_orgs` limits the run to some organizations, for example to re-run one by hand.
    """
    today = today or today_ist()
    summary = BillingSummary()
    async with sessions() as session:
        org_ids = list((await session.execute(text("SELECT org_id FROM retainer_orgs"))).scalars())
    if only_orgs is not None:
        org_ids = [o for o in org_ids if o in only_orgs]
    for org_id in org_ids:
        async with _tenant(sessions, org_id) as session:
            if await session.scalar(
                text("SELECT 1 FROM org_suspensions WHERE org_id = :org"), {"org": org_id}
            ):
                continue
            active = (
                (
                    await session.execute(
                        select(Retainer).where(
                            Retainer.org_id == org_id, Retainer.status == "active"
                        )
                    )
                )
                .scalars()
                .all()
            )
            plans = []
            for retainer in active:
                ctx = _ctx(session, org_id, retainer.created_by)
                taken = await retainers._taken(ctx, retainer.id)
                due, missed = retainers.unbilled_plan(retainer, taken, today)
                summary.missed += len(missed)
                plans.append((retainer.id, retainer.created_by, retainer.auto_issue, due))
        for retainer_id, user_id, auto_issue, due in plans:
            for period in due:  # oldest first, each in its own transaction
                invoice_id = await _bill_one(
                    sessions, org_id, user_id, retainer_id, period, summary
                )
                if invoice_id and auto_issue:
                    await _issue_one(sessions, org_id, user_id, invoice_id, summary)
    return summary


async def _bill_one(
    sessions: async_sessionmaker[AsyncSession],
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    retainer_id: uuid.UUID,
    period: date,
    summary: BillingSummary,
) -> uuid.UUID | None:
    try:
        async with _tenant(sessions, org_id) as session:
            ctx = _ctx(session, org_id, user_id)
            invoice_id = await retainers.bill_period(ctx, retainer_id, period, manual=False)
            if invoice_id is None:
                await session.rollback()  # someone else billed it, or the retainer was paused
                return None
            await session.commit()
    except AppError as exc:
        # For example the client was archived or lost its state. The month stays unbilled and
        # is retried tomorrow, once a person has fixed the cause.
        log.warning(
            "retainer %s %s not billed: %s", retainer_id, period, exc.details or exc.message
        )
        summary.failed += 1
        return None
    summary.created.append(invoice_id)
    return invoice_id


async def _issue_one(
    sessions: async_sessionmaker[AsyncSession],
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    invoice_id: uuid.UUID,
    summary: BillingSummary,
) -> None:
    # A separate transaction, so a failure here (for example no invoice prefix yet) still leaves
    # the draft for a person to review.
    try:
        async with _tenant(sessions, org_id) as session:
            await invoices.issue_invoice(_ctx(session, org_id, user_id), invoice_id, None)
    except AppError as exc:
        log.warning("invoice %s drafted but not issued: %s", invoice_id, exc.details or exc.message)
        summary.failed += 1
        return
    summary.issued += 1
