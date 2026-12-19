import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from app.api.deps import TenantContext, require
from app.schemas.common import Page
from app.schemas.retainers import (
    BillOut,
    MissedOut,
    PeriodOut,
    RetainerCreate,
    RetainerOut,
    RetainerPatch,
)
from app.services import retainers as svc

router = APIRouter(prefix="/orgs/{org_id}", tags=["retainers"])
Read = Annotated[TenantContext, require("retainer:read")]
Write = Annotated[TenantContext, require("retainer:write")]


@router.get("/retainers", operation_id="listRetainers")
async def list_retainers(
    ctx: Read,
    q: Annotated[str | None, Query(max_length=100)] = None,
    client_id: uuid.UUID | None = None,
    status: Literal["active", "paused", "ended"] | None = None,
    sort: Annotated[str | None, Query(max_length=30)] = None,
    page: Annotated[int, Query(ge=1, le=10000)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[RetainerOut]:
    return await svc.list_retainers(
        ctx, q=q, client_id=client_id, status=status, sort=sort, page=page, limit=limit
    )


@router.post("/retainers", status_code=201, operation_id="createRetainer")
async def create_retainer(ctx: Write, body: RetainerCreate) -> RetainerOut:
    return await svc.create_retainer(ctx, body)


# Declared before /retainers/{retainer_id}, which would otherwise try to parse "missed" as an id.
@router.get("/retainers/missed", operation_id="listMissedPeriods")
async def list_missed(ctx: Read) -> MissedOut:
    return await svc.list_missed(ctx)


@router.get("/retainers/{retainer_id}", operation_id="getRetainer")
async def get_retainer(ctx: Read, retainer_id: uuid.UUID) -> RetainerOut:
    return await svc.get_retainer(ctx, retainer_id)


@router.patch("/retainers/{retainer_id}", operation_id="updateRetainer")
async def update_retainer(ctx: Write, retainer_id: uuid.UUID, body: RetainerPatch) -> RetainerOut:
    return await svc.update_retainer(ctx, retainer_id, body)


@router.delete("/retainers/{retainer_id}", status_code=204, operation_id="deleteRetainer")
async def delete_retainer(ctx: Write, retainer_id: uuid.UUID) -> Response:
    await svc.delete_retainer(ctx, retainer_id)
    return Response(status_code=204)


@router.post("/retainers/{retainer_id}/pause", operation_id="pauseRetainer")
async def pause_retainer(ctx: Write, retainer_id: uuid.UUID) -> RetainerOut:
    return await svc.pause_retainer(ctx, retainer_id)


@router.post("/retainers/{retainer_id}/resume", operation_id="resumeRetainer")
async def resume_retainer(ctx: Write, retainer_id: uuid.UUID) -> RetainerOut:
    return await svc.resume_retainer(ctx, retainer_id)


@router.post("/retainers/{retainer_id}/end", operation_id="endRetainer")
async def end_retainer(ctx: Write, retainer_id: uuid.UUID) -> RetainerOut:
    return await svc.end_retainer(ctx, retainer_id)


@router.get("/retainers/{retainer_id}/periods", operation_id="listRetainerPeriods")
async def list_periods(ctx: Read, retainer_id: uuid.UUID) -> list[PeriodOut]:
    return await svc.list_periods(ctx, retainer_id)


@router.post(
    "/retainers/{retainer_id}/periods/{period_start}/bill",
    status_code=201,
    operation_id="billRetainerPeriod",
)
async def bill_period(ctx: Write, retainer_id: uuid.UUID, period_start: date) -> BillOut:
    return BillOut(invoice_id=await svc.bill_now(ctx, retainer_id, period_start))


@router.post(
    "/retainers/{retainer_id}/periods/{period_start}/skip",
    status_code=204,
    operation_id="skipRetainerPeriod",
)
async def skip_period(ctx: Write, retainer_id: uuid.UUID, period_start: date) -> Response:
    await svc.skip_period(ctx, retainer_id, period_start)
    return Response(status_code=204)


@router.delete(
    "/retainers/{retainer_id}/periods/{period_start}",
    status_code=204,
    operation_id="reopenRetainerPeriod",
)
async def reopen_period(ctx: Write, retainer_id: uuid.UUID, period_start: date) -> Response:
    await svc.reopen_period(ctx, retainer_id, period_start)
    return Response(status_code=204)
