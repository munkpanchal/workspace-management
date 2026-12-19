import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from app.api.deps import TenantContext, require
from app.schemas.invoices import (
    InvoiceCreate,
    InvoiceOut,
    InvoicePage,
    InvoicePatch,
    IssueIn,
    PdfLink,
    SendIn,
    VoidIn,
)
from app.services import invoices as svc

router = APIRouter(prefix="/orgs/{org_id}", tags=["invoices"])
Read = Annotated[TenantContext, require("invoice:read")]
Write = Annotated[TenantContext, require("invoice:write")]
Issue = Annotated[TenantContext, require("invoice:issue")]
Void = Annotated[TenantContext, require("invoice:void")]


@router.get("/invoices", operation_id="listInvoices")
async def list_invoices(
    ctx: Read,
    status: Literal["draft", "issued", "void"] | None = None,
    client_id: uuid.UUID | None = None,
    issued_from: date | None = None,
    issued_to: date | None = None,
    q: Annotated[str | None, Query(max_length=50)] = None,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> InvoicePage:
    return await svc.list_invoices(
        ctx,
        status=status,
        client_id=client_id,
        issued_from=issued_from,
        issued_to=issued_to,
        q=q,
        cursor=cursor,
        limit=limit,
    )


@router.post("/invoices", status_code=201, operation_id="createInvoice")
async def create_invoice(ctx: Write, body: InvoiceCreate) -> InvoiceOut:
    return await svc.create_invoice(ctx, body)


@router.get("/invoices/{invoice_id}", operation_id="getInvoice")
async def get_invoice(ctx: Read, invoice_id: uuid.UUID) -> InvoiceOut:
    return await svc.get_invoice(ctx, invoice_id)


@router.patch("/invoices/{invoice_id}", operation_id="updateInvoice")
async def update_invoice(ctx: Write, invoice_id: uuid.UUID, body: InvoicePatch) -> InvoiceOut:
    return await svc.update_invoice(ctx, invoice_id, body)


@router.delete("/invoices/{invoice_id}", status_code=204, operation_id="deleteInvoice")
async def delete_invoice(ctx: Write, invoice_id: uuid.UUID) -> Response:
    await svc.delete_invoice(ctx, invoice_id)
    return Response(status_code=204)


@router.post("/invoices/{invoice_id}/issue", operation_id="issueInvoice")
async def issue_invoice(
    ctx: Issue, invoice_id: uuid.UUID, body: IssueIn | None = None
) -> InvoiceOut:
    return await svc.issue_invoice(ctx, invoice_id, body.issue_date if body else None)


@router.post("/invoices/{invoice_id}/void", operation_id="voidInvoice")
async def void_invoice(ctx: Void, invoice_id: uuid.UUID, body: VoidIn) -> InvoiceOut:
    return await svc.void_invoice(ctx, invoice_id, body.reason)


@router.post("/invoices/{invoice_id}/send", status_code=202, operation_id="sendInvoice")
async def send_invoice(ctx: Issue, invoice_id: uuid.UUID, body: SendIn) -> Response:
    await svc.send_invoice(ctx, invoice_id, body)
    return Response(status_code=202)


@router.get("/invoices/{invoice_id}/pdf", operation_id="getInvoicePdf")
async def invoice_pdf(ctx: Read, invoice_id: uuid.UUID) -> PdfLink:
    return await svc.pdf_link(ctx, invoice_id)
