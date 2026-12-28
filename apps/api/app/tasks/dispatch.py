"""Run background jobs. TASK_BACKEND=celery queues them; inline runs them inside the request, for
serverless hosts that have no worker process.

Celery is imported only when a job is queued, so importing the API (for example to export the
OpenAPI schema) needs no broker settings.
"""

import logging
import smtplib
import uuid

from app.core.config import get_settings
from app.core.errors import AppError
from app.services import invoice_delivery

log = logging.getLogger(__name__)


async def enqueue_render(org_id: uuid.UUID, invoice_id: uuid.UUID) -> None:
    """Best effort: a failure here must not fail an issue that already committed.

    The PDF endpoint tries again when no file exists yet, so nothing is lost.
    """
    try:
        if get_settings().task_backend == "inline":
            await invoice_delivery.render_invoice(org_id, invoice_id)
        else:
            from app.tasks.invoices import render_invoice_task

            render_invoice_task.delay(str(org_id), str(invoice_id))
    except Exception:
        log.exception("could not render or queue the PDF for invoice %s", invoice_id)


async def enqueue_send(
    org_id: uuid.UUID, invoice_id: uuid.UUID, to: list[str], message: str | None
) -> None:
    if get_settings().task_backend == "inline":
        try:
            await invoice_delivery.email_invoice(org_id, invoice_id, to, message)
        except (OSError, smtplib.SMTPException) as exc:
            # No worker to retry, so the caller has to hear about it.
            log.exception("could not email invoice %s", invoice_id)
            raise AppError(
                502, "mail_send_failed", "The email could not be sent. Try again."
            ) from exc
        return
    from app.tasks.invoices import send_invoice_task

    send_invoice_task.delay(str(org_id), str(invoice_id), to, message)
