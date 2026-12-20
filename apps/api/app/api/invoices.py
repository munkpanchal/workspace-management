import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request, Response

from app.api.deps import LimiterDep, SettingsDep, TenantContext, require
from app.api.idempotent import IdempotencyKey, run_once
from app.core.errors import forbidden
from app.core.permissions import has_permission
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
from app.schemas.payments import CreditNoteCreate, CreditNoteOut
from app.services import credit_notes
from app.services import invoices as svc

router = APIRouter(prefix="/orgs/{org_id}", tags=["invoices"])
Read = Annotated[TenantContext, require("invoice:read")]
Write = Annotated[TenantContext, require("invoice:write")]
Issue = Annotated[TenantContext, require("invoice:issue")]
Void = Annotated[TenantContext, require("invoice:void")]


def _payments_visible(ctx: TenantContext) -> bool:
    return has_permission(ctx.role, "payment:read")


@router.get("/invoices", operation_id="listInvoices", response_model_exclude_unset=True)
async def list_invoices(
    ctx: Read,
    status: Literal["draft", "issued", "void"] | None = None,
    client_id: uuid.UUID | None = None,
    issued_from: date | None = None,
    issued_to: date | None = None,
    q: Annotated[str | None, Query(max_length=50)] = None,
    payment_status: Literal["unpaid", "partial", "paid"] | None = None,
    from_retainer: bool = False,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> InvoicePage:
    if payment_status and not _payments_visible(ctx):
        raise forbidden()  # filtering by payment status would reveal it
    return await svc.list_invoices(
        ctx,
        payment_status=payment_status,
        from_retainer=from_retainer,
        include_payments=_payments_visible(ctx),
        status=status,
        client_id=client_id,
        issued_from=issued_from,
        issued_to=issued_to,
        q=q,
        cursor=cursor,
        limit=limit,
    )


@router.post("/invoices", status_code=201, operation_id="createInvoice")
async def create_invoice(
    ctx: Write, body: InvoiceCreate, request: Request, idempotency_key: IdempotencyKey = None
) -> InvoiceOut:
    out: InvoiceOut = await run_once(
        ctx, request, body, idempotency_key, lambda c: svc.create_invoice(c, body)
    )
    return out


@router.get("/invoices/{invoice_id}", operation_id="getInvoice", response_model_exclude_unset=True)
async def get_invoice(ctx: Read, invoice_id: uuid.UUID) -> InvoiceOut:
    return await svc.get_invoice(ctx, invoice_id, include_payments=_payments_visible(ctx))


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
async def send_invoice(
    ctx: Issue, invoice_id: uuid.UUID, body: SendIn, limiter: LimiterDep, settings: SettingsDep
) -> Response:
    await limiter.hit(f"org:{ctx.org_id}:rl:send:{ctx.user_id}", settings.rl_send_user)
    await svc.send_invoice(ctx, invoice_id, body)
    return Response(status_code=202)


@router.get(
    "/invoices/{invoice_id}/preview",
    operation_id="previewDraftInvoice",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
async def preview_draft(
    ctx: Read, invoice_id: uuid.UUID, limiter: LimiterDep, settings: SettingsDep
) -> Response:
    """A draft rendered as it would look if issued now, with a DRAFT mark and no number."""
    await limiter.hit(f"org:{ctx.org_id}:rl:pdf:{ctx.user_id}", settings.rl_pdf_user)
    pdf = await svc.preview_draft(ctx, invoice_id)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="draft-preview.pdf"'},
    )


@router.get("/invoices/{invoice_id}/pdf", operation_id="getInvoicePdf")
async def invoice_pdf(
    ctx: Read, invoice_id: uuid.UUID, limiter: LimiterDep, settings: SettingsDep
) -> PdfLink:
    await limiter.hit(f"org:{ctx.org_id}:rl:pdf:{ctx.user_id}", settings.rl_pdf_user)
    return await svc.pdf_link(ctx, invoice_id)


@router.get("/invoices/{invoice_id}/credit-notes", operation_id="listCreditNotes")
async def list_credit_notes(ctx: Read, invoice_id: uuid.UUID) -> list[CreditNoteOut]:
    return await credit_notes.list_credit_notes(ctx, invoice_id)


@router.post(
    "/invoices/{invoice_id}/credit-notes", status_code=201, operation_id="createCreditNote"
)
async def create_credit_note(
    ctx: Issue, invoice_id: uuid.UUID, body: CreditNoteCreate
) -> CreditNoteOut:
    return await credit_notes.create_credit_note(ctx, invoice_id, body)
