"""Render and email issued invoices. Shared by the Celery tasks and the inline task backend."""

import asyncio
import uuid
from collections.abc import Awaitable, Callable

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.storage import get_storage, org_key
from app.db.session import make_engine
from app.models.agency import Invoice, InvoiceLine
from app.services import logo as logo_image
from app.services.invoice_pdf import render_invoice_pdf, sha256
from app.services.mailer import send_mail


def _logo_bytes(inv: Invoice, org_id: uuid.UUID) -> bytes | None:
    return logo_image.stored((inv.org_snapshot or {}).get("logo_key"), org_id)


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
    data = render_invoice_pdf(inv, lines, _logo_bytes(inv, org_id))
    key = org_key(org_id, "invoices", f"{inv.id}.pdf")
    storage.put(key, data, "application/pdf")
    inv.pdf_key = key
    inv.pdf_sha256 = sha256(data)
    await session.commit()
    return key


async def _in_tenant[T](org_id: uuid.UUID, work: Callable[[AsyncSession], Awaitable[T]]) -> T:
    engine = make_engine(get_settings())
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            await session.execute(
                text("SELECT set_config('app.current_org', :v, true)"), {"v": str(org_id)}
            )
            return await work(session)
    finally:
        await engine.dispose()


async def render_invoice(org_id: uuid.UUID, invoice_id: uuid.UUID) -> str:
    return await _in_tenant(org_id, lambda s: render_and_store(s, org_id, invoice_id))


async def email_invoice(
    org_id: uuid.UUID, invoice_id: uuid.UUID, to: list[str], message: str | None
) -> None:
    async def work(session: AsyncSession) -> tuple[str, str, bytes]:
        # Read before rendering: render_and_store commits, which drops the transaction-local
        # tenant, and row level security would then hide the invoice.
        inv = (
            await session.execute(
                select(Invoice).where(Invoice.id == invoice_id, Invoice.org_id == org_id)
            )
        ).scalar_one()
        key = await render_and_store(session, org_id, invoice_id)
        data = get_storage().get(key)
        assert data is not None and inv.number and inv.org_snapshot  # noqa: S101
        org = inv.org_snapshot
        return inv.number, str(org.get("legal_name") or org.get("name")), data

    number, sender, pdf = await _in_tenant(org_id, work)
    # smtplib blocks, and inline mode calls this from the web process's event loop.
    await asyncio.to_thread(
        send_mail,
        to,
        f"Invoice {number} from {sender}".replace("\n", " "),
        message or f"Please find invoice {number} attached.",
        (number.replace("/", "-") + ".pdf", pdf, "application/pdf"),
    )
