import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter

from app.api.deps import TenantContext, require
from app.core.errors import forbidden
from app.core.permissions import has_permission
from app.schemas.reports import AgingReport, MarginReport, RetainerReport, RevenueReport
from app.services import reports as svc

router = APIRouter(prefix="/orgs/{org_id}/reports", tags=["reports"])
Read = Annotated[TenantContext, require("report:read")]
Margin = Annotated[TenantContext, require("margin:read")]


@router.get("/aging", operation_id="getAgingReport")
async def aging(ctx: Read, client_id: uuid.UUID | None = None) -> AgingReport:
    return await svc.aging(ctx, client_id)


@router.get("/revenue", operation_id="getRevenueReport")
async def revenue(
    ctx: Read,
    from_month: date | None = None,
    to_month: date | None = None,
    client_id: uuid.UUID | None = None,
) -> RevenueReport:
    return await svc.revenue(ctx, from_month, to_month, client_id)


@router.get("/margin", operation_id="getMarginReport")
async def margin(ctx: Margin, client_id: uuid.UUID | None = None) -> MarginReport:
    # The payload carries cost, so it also needs cost:read should the two ever diverge.
    if not has_permission(ctx.role, "cost:read"):
        raise forbidden()
    return await svc.margin(ctx, client_id)


@router.get("/retainers", operation_id="getRetainerReport")
async def retainers(ctx: Read) -> RetainerReport:
    return await svc.retainers(ctx)
