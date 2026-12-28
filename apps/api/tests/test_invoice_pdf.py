import asyncio
import uuid
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.config import Settings
from app.core.storage import LocalStorage, get_storage, org_key
from app.services.invoice_pdf import inr, render_invoice_pdf, sha256
from app.tasks.invoices import render_and_store
from tests.conftest import Account, TenantSession, signup
from tests.invoicing import base, issue, new_invoice, ready_org


async def _issued(c: httpx.AsyncClient) -> tuple[Account, dict[str, Any]]:
    who = await signup(c)
    await ready_org(c, who)
    inv = await new_invoice(c, who)
    return who, (await issue(c, who, inv["id"])).json()


async def _render(engine: AsyncEngine, who: Account, invoice_id: str) -> str:
    """What the Celery task does, run inline against the test database."""
    async with AsyncSession(engine, expire_on_commit=False) as s:
        await s.execute(
            text("SELECT set_config('app.current_org', :v, true)"), {"v": str(who.org_id)}
        )
        return await render_and_store(s, who.org_id, uuid.UUID(invoice_id))


async def _stored(
    tenant_session: TenantSession, who: Account, invoice_id: str
) -> tuple[str | None, str | None]:
    async with tenant_session(org_id=who.org_id) as s:
        row = (
            await s.execute(
                text("SELECT pdf_key, pdf_sha256 FROM invoices WHERE id = :i"), {"i": invoice_id}
            )
        ).one()
    return row.pdf_key, row.pdf_sha256


def test_indian_digit_grouping() -> None:
    assert [inr(x) for x in (0, 5, 99, 100, 123456, 12345678, 100000000, 1234567890)] == [
        "0.00",
        "0.05",
        "0.99",
        "1.00",
        "1,234.56",
        "1,23,456.78",
        "10,00,000.00",
        "1,23,45,678.90",
    ]


async def test_pdf_is_pending_then_ready_and_downloads(
    client: httpx.AsyncClient,
    engine: AsyncEngine,
    tenant_session: TenantSession,
    jobs: dict[str, list[tuple[object, ...]]],
) -> None:
    who, inv = await _issued(client)
    url = f"{base(who)}/invoices/{inv['id']}/pdf"
    pending = await client.get(url, headers=who.headers)
    assert pending.json() == {"status": "pending", "url": None, "expires_in": None}
    assert len(jobs["render"]) == 2  # once at issue, once because the file was still missing

    key = await _render(engine, who, inv["id"])
    assert key == org_key(who.org_id, "invoices", f"{inv['id']}.pdf")
    stored_key, digest = await _stored(tenant_session, who, inv["id"])
    assert stored_key == key and digest is not None

    ready = (await client.get(url, headers=who.headers)).json()
    assert ready["status"] == "ready" and ready["expires_in"] == 300
    # The link is fetched without any credentials, like a browser following a presigned URL.
    async with httpx.AsyncClient(
        transport=client._transport, base_url=str(client.base_url)
    ) as anon:
        got = await anon.get(ready["url"])
    assert got.status_code == 200 and got.headers["content-type"] == "application/pdf"
    assert got.content.startswith(b"%PDF") and sha256(got.content) == digest
    assert (
        "attachment" in got.headers["content-disposition"]
        and got.headers["cache-control"] == "private, no-store"
    )


async def test_download_links_cannot_be_forged_or_reused_after_expiry(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    who, inv = await _issued(client)
    key = await _render(engine, who, inv["id"])
    link = (await client.get(f"{base(who)}/invoices/{inv['id']}/pdf", headers=who.headers)).json()[
        "url"
    ]
    ok = await client.get(link)
    assert ok.status_code == 200
    assert (await client.get(link.replace("filename=", "filename=x"))).status_code == 404
    assert (await client.get(link[:-3] + "AAA")).status_code == 404
    other = org_key(uuid.uuid4(), "invoices", f"{inv['id']}.pdf")
    assert (
        await client.get(link.replace(key.replace("/", "%2F"), other.replace("/", "%2F")))
    ).status_code == 404
    expired = get_storage().download_url(key, "x.pdf", ttl_seconds=-5)
    assert (await client.get(expired)).status_code == 404
    assert (
        await client.get(
            "/api/v1/files?key=../../etc/passwd&expires=9999999999&filename=a.pdf&sig=x"
        )
    ).status_code == 404


async def test_rendering_is_idempotent_and_reproducible_from_snapshots(
    client: httpx.AsyncClient, engine: AsyncEngine, tenant_session: TenantSession
) -> None:
    who, inv = await _issued(client)
    key = await _render(engine, who, inv["id"])
    _, first = await _stored(tenant_session, who, inv["id"])
    assert await _render(engine, who, inv["id"]) == key  # file exists: nothing to do

    # Lose the file, change the live client and organization, then render again.
    storage = get_storage()
    assert isinstance(storage, LocalStorage)
    storage._path(key).unlink()
    await client.patch(
        f"{base(who)}/clients/{inv['client_id']}",
        headers=who.headers,
        json={"legal_name": "Changed Ltd", "billing_address": "Elsewhere"},
    )
    await client.put(
        f"{base(who)}/settings",
        headers=who.headers,
        json={
            "name": "Other Name",
            "state_code": "29",
            "invoice_prefix": "ZZ",
            "bank_details": "NEW BANK",
        },
    )
    await asyncio.sleep(1.1)  # timestamps in the file have one second resolution
    await _render(engine, who, inv["id"])
    _, second = await _stored(tenant_session, who, inv["id"])
    assert second == first, "the PDF must come from the snapshots, not live data"


async def test_pdf_content_reflects_the_invoice(
    client: httpx.AsyncClient, engine: AsyncEngine
) -> None:
    from sqlalchemy import select

    from app.models.agency import Invoice, InvoiceLine

    who, inv = await _issued(client)
    async with AsyncSession(engine) as s:
        await s.execute(
            text("SELECT set_config('app.current_org', :v, true)"), {"v": str(who.org_id)}
        )
        row = (
            await s.execute(select(Invoice).where(Invoice.id == uuid.UUID(inv["id"])))
        ).scalar_one()
        lines = list(
            (await s.execute(select(InvoiceLine).where(InvoiceLine.invoice_id == row.id))).scalars()
        )
        data = render_invoice_pdf(row, lines)
        row.org_snapshot = {**(row.org_snapshot or {}), "legal_name": "Different Legal Name"}
        changed = render_invoice_pdf(row, lines)
    assert data.startswith(b"%PDF") and data != changed


async def test_a_draft_has_no_pdf(client: httpx.AsyncClient, engine: AsyncEngine) -> None:
    who = await signup(client)
    await ready_org(client, who)
    draft = await new_invoice(client, who)
    r = await client.get(f"{base(who)}/invoices/{draft['id']}/pdf", headers=who.headers)
    assert r.status_code == 409
    with pytest.raises(ValueError, match="not issued"):
        await _render(engine, who, draft["id"])


async def test_storage_keys_are_confined_to_the_organization_prefix() -> None:
    for bad in (
        "../x",
        "orgs/x/invoices/a.pdf",
        "orgs/" + "0" * 36 + "/invoices/../../a",
        "/etc/passwd",
    ):
        with pytest.raises(ValueError, match="invalid storage key"):
            get_storage().get(bad)
    with pytest.raises(ValueError, match="invalid"):
        org_key(uuid.uuid4(), "invoices", "../evil.pdf")


# ---- email ------------------------------------------------------------------------------


@pytest.fixture
def smtp_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    configured = Settings(jwt_secret="x" * 32, smtp_host="localhost")
    monkeypatch.setattr("app.services.invoices.get_settings", lambda: configured)


async def test_send_queues_the_email(
    client: httpx.AsyncClient, smtp_configured: None, jobs: dict[str, list[tuple[object, ...]]]
) -> None:
    who, inv = await _issued(client)
    r = await client.post(
        f"{base(who)}/invoices/{inv['id']}/send",
        headers=who.headers,
        json={"to": ["Billing@Client.example"], "message": "Hello"},
    )
    assert r.status_code == 202
    assert jobs["send"] == [(who.org_id, uuid.UUID(inv["id"]), ["Billing@client.example"], "Hello")]


async def test_send_validates_and_requires_an_issued_invoice(
    client: httpx.AsyncClient, smtp_configured: None, jobs: dict[str, list[tuple[object, ...]]]
) -> None:
    who, inv = await _issued(client)
    url = f"{base(who)}/invoices/{inv['id']}/send"
    bads: list[dict[str, object]] = [
        {"to": []},
        {"to": ["nope"]},
        {"to": ["a@b.example"] * 6},
        {"to": ["a@b.example\nBcc: x@y.example"]},
    ]
    for bad in bads:
        assert (await client.post(url, headers=who.headers, json=bad)).status_code == 422
    draft = await new_invoice(client, who)
    r = await client.post(
        f"{base(who)}/invoices/{draft['id']}/send",
        headers=who.headers,
        json={"to": ["a@b.example"]},
    )
    assert r.status_code == 409
    assert jobs["send"] == []


async def test_send_without_smtp_is_503(
    client: httpx.AsyncClient, jobs: dict[str, list[tuple[object, ...]]]
) -> None:
    who, inv = await _issued(client)
    r = await client.post(
        f"{base(who)}/invoices/{inv['id']}/send", headers=who.headers, json={"to": ["a@b.example"]}
    )
    assert r.status_code == 503 and r.json()["error"]["code"] == "mail_not_configured"
    assert jobs["send"] == []


def test_send_mail_builds_the_message_with_the_pdf(monkeypatch: pytest.MonkeyPatch) -> None:
    from email.message import EmailMessage

    from app.services import mailer

    sent: list[EmailMessage] = []

    class FakeSMTP:
        def __init__(self, host: str, port: int, timeout: int) -> None:
            self.args = (host, port)

        def __enter__(self) -> "FakeSMTP":
            return self

        def __exit__(self, *a: object) -> None: ...

        def starttls(self) -> None: ...

        def login(self, user: str, password: str) -> None: ...

        def send_message(self, msg: EmailMessage) -> None:
            sent.append(msg)

    configured = Settings(
        jwt_secret="x" * 32, smtp_host="mail.example", mail_from="billing@studio.example"
    )
    monkeypatch.setattr(mailer, "get_settings", lambda: configured)
    monkeypatch.setattr("smtplib.SMTP", FakeSMTP)
    mailer.send_mail(
        ["a@b.example"], "Invoice X", "Body", ("x.pdf", b"%PDF-1.7", "application/pdf")
    )
    (msg,) = sent
    assert msg["From"] == "billing@studio.example" and msg["To"] == "a@b.example"
    (attachment,) = list(msg.iter_attachments())
    assert (
        attachment.get_filename() == "x.pdf" and attachment.get_content_type() == "application/pdf"
    )
    with pytest.raises(ValueError, match="linefeed"):
        mailer.send_mail(["a@b.example"], "bad\nBcc: x@y.example", "Body")


def test_a_worker_process_resolves_every_foreign_key() -> None:
    """The Celery worker never imports the API, so models must register their own tables.

    Regression: Invoice.created_by references users, and the worker crashed mapping it when
    nothing had imported the user model. Run in a fresh interpreter to reproduce that.
    """
    import subprocess
    import sys

    code = (
        "from app.models.agency import Invoice\n"
        "from sqlalchemy.orm import configure_mappers\n"
        "configure_mappers()\n"
        "from sqlalchemy import select\n"
        "str(select(Invoice))\n"
        "from sqlalchemy.schema import sort_tables\n"
        "from app.models.base import Base\n"
        "sort_tables(Base.metadata.tables.values())\n"
        "Invoice.__table__.c.created_by.foreign_keys.copy().pop().column\n"
    )
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
