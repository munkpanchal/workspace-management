import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.api.deps import TenantContext, require
from app.api.idempotent import IdempotencyKey, run_once
from app.schemas.payments import (
    AllocationIn,
    ClientSummary,
    PaymentCreate,
    PaymentOut,
    PaymentPage,
)
from app.services import payments as svc

router = APIRouter(prefix="/orgs/{org_id}", tags=["payments"])
Read = Annotated[TenantContext, require("payment:read")]
Write = Annotated[TenantContext, require("payment:write")]


@router.get("/payments", operation_id="listPayments")
async def list_payments(
    ctx: Read,
    client_id: uuid.UUID | None = None,
    received_from: date | None = None,
    received_to: date | None = None,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> PaymentPage:
    return await svc.list_payments(
        ctx,
        client_id=client_id,
        received_from=received_from,
        received_to=received_to,
        cursor=cursor,
        limit=limit,
    )


@router.post("/payments", status_code=201, operation_id="createPayment")
async def create_payment(
    ctx: Write, body: PaymentCreate, request: Request, idempotency_key: IdempotencyKey = None
) -> PaymentOut:
    out: PaymentOut = await run_once(
        ctx, request, body, idempotency_key, lambda c: svc.create_payment(c, body)
    )
    return out


@router.get("/payments/{payment_id}", operation_id="getPayment")
async def get_payment(ctx: Read, payment_id: uuid.UUID) -> PaymentOut:
    return await svc.get_payment(ctx, payment_id)


@router.delete("/payments/{payment_id}", status_code=204, operation_id="deletePayment")
async def delete_payment(ctx: Write, payment_id: uuid.UUID) -> Response:
    await svc.delete_payment(ctx, payment_id)
    return Response(status_code=204)


@router.post("/payments/{payment_id}/allocations", status_code=201, operation_id="createAllocation")
async def add_allocation(ctx: Write, payment_id: uuid.UUID, body: AllocationIn) -> PaymentOut:
    return await svc.add_allocation(ctx, payment_id, body)


@router.delete(
    "/payments/{payment_id}/allocations/{allocation_id}",
    status_code=204,
    operation_id="deleteAllocation",
)
async def delete_allocation(
    ctx: Write, payment_id: uuid.UUID, allocation_id: uuid.UUID
) -> Response:
    await svc.delete_allocation(ctx, payment_id, allocation_id)
    return Response(status_code=204)


@router.get("/clients/{client_id}/summary", operation_id="getClientSummary")
async def client_summary(ctx: Read, client_id: uuid.UUID) -> ClientSummary:
    return await svc.client_summary(ctx, client_id)
