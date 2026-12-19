import asyncio
import logging
import smtplib
import uuid

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.storage import get_storage, org_key
from app.db.session import make_engine
from app.models.agency import Invoice, InvoiceLine
from app.services.invoice_pdf import render_invoice_pdf, sha256
from app.services.mailer import send_mail
from app.tasks.celery_app import celery_app

log = logging.getLogger(__name__)


async def render_and_store(session: AsyncSession, org_id: uuid.UUID, invoice_id: uuid.UUID) -> str:
    """Idempotent: a stored PDF is kept; otherwise it is rendered and recorded.

    The caller has already set the tenant on the session's transaction.
    """
    inv = (
        await session.execute(
            select(Invoice).where(Invoice.id == invoice_id, Invoice.org_id == org_id)
        )
    ).scalar_one()
    if inv.status == "draft" or inv.number is None:
        raise ValueError("invoice is not issued")
    storage = get_storage()
    if inv.pdf_key and storage.get(inv.pdf_key) is not None:
        return inv.pdf_key
    lines = list(
        (
            await session.execute(
                select(InvoiceLine)
                .where(InvoiceLine.org_id == org_id, InvoiceLine.invoice_id == invoice_id)
                .order_by(InvoiceLine.line_no)
            )
        ).scalars()
    )
    data = render_invoice_pdf(inv, lines)
    key = org_key(org_id, "invoices", f"{inv.id}.pdf")
    storage.put(key, data, "application/pdf")
    inv.pdf_key = key
    inv.pdf_sha256 = sha256(data)
    await session.commit()
    return key


async def _in_tenant(org_id: uuid.UUID, work):  # type: ignore[no-untyped-def]
    engine = make_engine(get_settings())
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            await session.execute(
                text("SELECT set_config('app.current_org', :v, true)"), {"v": str(org_id)}
            )
            return await work(session)
    finally:
        await engine.dispose()


@celery_app.task(  # type: ignore[untyped-decorator]
    name="invoices.render_pdf", autoretry_for=(OSError,), retry_backoff=True, max_retries=3
)
def render_invoice_task(org_id: str, invoice_id: str) -> str:
    oid, iid = uuid.UUID(org_id), uuid.UUID(invoice_id)
    return asyncio.run(_in_tenant(oid, lambda s: render_and_store(s, oid, iid)))  # type: ignore[no-any-return]


@celery_app.task(  # type: ignore[untyped-decorator]
    name="invoices.send_email",
    autoretry_for=(OSError, smtplib.SMTPException),
    retry_backoff=True,
    max_retries=3,
)
def send_invoice_task(org_id: str, invoice_id: str, to: list[str], message: str | None) -> None:
    oid, iid = uuid.UUID(org_id), uuid.UUID(invoice_id)

    async def work(session: AsyncSession) -> tuple[str, str, bytes]:
        key = await render_and_store(session, oid, iid)
        inv = (await session.execute(select(Invoice).where(Invoice.id == iid))).scalar_one()
        data = get_storage().get(key)
        assert data is not None and inv.number and inv.org_snapshot  # noqa: S101
        org = inv.org_snapshot
        return inv.number, str(org.get("legal_name") or org.get("name")), data

    number, sender, pdf = asyncio.run(_in_tenant(oid, work))
    body = message or f"Please find invoice {number} attached."
    send_mail(
        to,
        f"Invoice {number} from {sender}".replace("\n", " "),
        body,
        (number.replace("/", "-") + ".pdf", pdf, "application/pdf"),
    )


def enqueue_render(org_id: uuid.UUID, invoice_id: uuid.UUID) -> None:
    """Best effort: a broker outage must not fail an issue that already committed.

    The PDF endpoint enqueues again when no file exists yet, so nothing is lost.
    """
    try:
        render_invoice_task.delay(str(org_id), str(invoice_id))
    except Exception:
        log.exception("could not enqueue PDF render for invoice %s", invoice_id)


def enqueue_send(
    org_id: uuid.UUID, invoice_id: uuid.UUID, to: list[str], message: str | None
) -> None:
    send_invoice_task.delay(str(org_id), str(invoice_id), to, message)
