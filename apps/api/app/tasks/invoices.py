import asyncio
import smtplib
import uuid

from app.services.invoice_delivery import (
    _logo_bytes,
    email_invoice,
    render_and_store,
    render_invoice,
)
from app.tasks.celery_app import celery_app

__all__ = ["_logo_bytes", "render_and_store", "render_invoice_task", "send_invoice_task"]


@celery_app.task(  # type: ignore[untyped-decorator]
    name="invoices.render_pdf", autoretry_for=(OSError,), retry_backoff=True, max_retries=3
)
def render_invoice_task(org_id: str, invoice_id: str) -> str:
    return asyncio.run(render_invoice(uuid.UUID(org_id), uuid.UUID(invoice_id)))


@celery_app.task(  # type: ignore[untyped-decorator]
    name="invoices.send_email",
    autoretry_for=(OSError, smtplib.SMTPException),
    retry_backoff=True,
    max_retries=3,
)
def send_invoice_task(org_id: str, invoice_id: str, to: list[str], message: str | None) -> None:
    asyncio.run(email_invoice(uuid.UUID(org_id), uuid.UUID(invoice_id), to, message))
