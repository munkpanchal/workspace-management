import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import LimiterDep, SettingsDep, TenantContext, require
from app.core.errors import forbidden
from app.core.permissions import has_permission
from app.domain.numbering import today_ist
from app.services import exports as svc

router = APIRouter(prefix="/orgs/{org_id}/exports", tags=["exports"])
Export = Annotated[TenantContext, require("export")]


def _csv(ctx: TenantContext, name: str, body: object) -> StreamingResponse:
    return StreamingResponse(
        body,  # type: ignore[arg-type]
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{name}-{today_ist().isoformat()}.csv"',
            # Financial data: never let a shared cache keep a copy.
            "Cache-Control": "no-store",
        },
    )


async def _throttle(ctx: TenantContext, limiter: LimiterDep, settings: SettingsDep) -> None:
    await limiter.hit(f"org:{ctx.org_id}:rl:export:{ctx.user_id}", settings.rl_export_user)


def _needs_payments(ctx: TenantContext) -> None:
    # These files carry payment figures, so they also need payment:read.
    if not has_permission(ctx.role, "payment:read"):
        raise forbidden()


@router.get("/invoices.csv", operation_id="exportInvoices")
async def export_invoices(
    ctx: Export,
    status: Literal["draft", "issued", "void"] | None = None,
    client_id: uuid.UUID | None = None,
    issued_from: date | None = None,
    issued_to: date | None = None,
    *,
    limiter: LimiterDep,
    settings: SettingsDep,
) -> StreamingResponse:
    _needs_payments(ctx)
    await _throttle(ctx, limiter, settings)
    stmt = svc.invoices_query(
        ctx, status=status, client_id=client_id, issued_from=issued_from, issued_to=issued_to
    )
    return _csv(
        ctx, "invoices", svc.stream_csv(ctx.session, svc.INVOICE_HEADER, stmt, svc.invoice_row)
    )


@router.get("/payments.csv", operation_id="exportPayments")
async def export_payments(
    ctx: Export,
    client_id: uuid.UUID | None = None,
    received_from: date | None = None,
    received_to: date | None = None,
    *,
    limiter: LimiterDep,
    settings: SettingsDep,
) -> StreamingResponse:
    _needs_payments(ctx)
    await _throttle(ctx, limiter, settings)
    stmt = svc.payments_query(
        ctx, client_id=client_id, received_from=received_from, received_to=received_to
    )
    return _csv(
        ctx, "payments", svc.stream_csv(ctx.session, svc.PAYMENT_HEADER, stmt, svc.payment_row)
    )


@router.get("/clients.csv", operation_id="exportClients")
async def export_clients(
    ctx: Export,
    limiter: LimiterDep,
    settings: SettingsDep,
    status: Literal["active", "archived"] | None = None,
) -> StreamingResponse:
    await _throttle(ctx, limiter, settings)
    stmt = svc.clients_query(ctx, status=status)
    return _csv(
        ctx, "clients", svc.stream_csv(ctx.session, svc.CLIENT_HEADER, stmt, svc.client_row)
    )
