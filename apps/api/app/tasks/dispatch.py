"""Queue background jobs. Imported by services; the Celery app is loaded only when a job is sent,
so importing the API (for example to export the OpenAPI schema) needs no broker settings."""

import logging
import uuid

log = logging.getLogger(__name__)


def enqueue_render(org_id: uuid.UUID, invoice_id: uuid.UUID) -> None:
    """Best effort: a broker outage must not fail an issue that already committed.

    The PDF endpoint enqueues again when no file exists yet, so nothing is lost.
    """
    try:
        from app.tasks.invoices import render_invoice_task

        render_invoice_task.delay(str(org_id), str(invoice_id))
    except Exception:
        log.exception("could not enqueue PDF render for invoice %s", invoice_id)


def enqueue_send(
    org_id: uuid.UUID, invoice_id: uuid.UUID, to: list[str], message: str | None
) -> None:
    from app.tasks.invoices import send_invoice_task

    send_invoice_task.delay(str(org_id), str(invoice_id), to, message)
