import uuid
from typing import Any

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError

from app.api.deps import TenantContext
from app.core.errors import AppError, not_found
from app.domain.tax_ids import check_tax_identity
from app.models.agency import Client, Contact
from app.schemas.clients import (
    ClientCreate,
    ClientOut,
    ClientPatch,
    ContactCreate,
    ContactOut,
    ContactPatch,
)
from app.schemas.common import Page
from app.services.common import escape_like, field_errors, order_by, paginate, violated

_SORTS = {"name": Client.name, "created_at": Client.created_at, "status": Client.status}
_IDENTITY = ("gstin", "pan", "state_code")


def _out(c: Client) -> ClientOut:
    return ClientOut.model_validate(c, from_attributes=True)


def _resolve_identity(values: dict[str, Any]) -> None:
    """Validate GSTIN, PAN and state together. A valid GSTIN fills in a missing state code."""
    errors = check_tax_identity(values.get("gstin"), values.get("pan"), values.get("state_code"))
    if errors:
        raise field_errors(errors)
    if values.get("gstin") and not values.get("state_code"):
        values["state_code"] = values["gstin"][:2]


async def list_clients(
    ctx: TenantContext,
    *,
    q: str | None,
    status: str | None,
    sort: str | None,
    page: int,
    limit: int,
) -> Page[ClientOut]:
    cond = [Client.org_id == ctx.org_id]
    if status:
        cond.append(Client.status == status)
    if q:
        like = f"%{escape_like(q.strip())}%"
        cond.append(
            or_(Client.name.ilike(like), Client.legal_name.ilike(like), Client.email.ilike(like))
        )
    total = (
        await ctx.session.execute(select(func.count()).select_from(Client).where(*cond))
    ).scalar_one()
    rows = (
        (
            await ctx.session.execute(
                paginate(
                    select(Client)
                    .where(*cond)
                    .order_by(*order_by(sort, _SORTS, "name", Client.id)),
                    page,
                    limit,
                )
            )
        )
        .scalars()
        .all()
    )
    return Page(items=[_out(c) for c in rows], total=total, page=page, limit=limit)


async def _get(ctx: TenantContext, client_id: uuid.UUID) -> Client:
    row = (
        await ctx.session.execute(
            select(Client).where(Client.id == client_id, Client.org_id == ctx.org_id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise not_found()
    return row


async def get_client(ctx: TenantContext, client_id: uuid.UUID) -> ClientOut:
    return _out(await _get(ctx, client_id))


async def create_client(ctx: TenantContext, body: ClientCreate) -> ClientOut:
    values = body.model_dump()
    _resolve_identity(values)
    client = Client(org_id=ctx.org_id, **values)
    ctx.session.add(client)
    try:
        await ctx.session.flush()
    except IntegrityError as exc:
        if violated(exc, "ux_clients_name"):
            raise field_errors({"name": "A client with this name already exists"}) from exc
        raise
    out = _out(client)
    await ctx.session.commit()
    return out


async def update_client(ctx: TenantContext, client_id: uuid.UUID, body: ClientPatch) -> ClientOut:
    client = await _get(ctx, client_id)
    patch = body.model_dump(exclude_unset=True)
    if patch.get("name") is None and "name" in patch:
        raise field_errors({"name": "Name cannot be empty"})
    merged = {f: getattr(client, f) for f in _IDENTITY} | {
        k: v for k, v in patch.items() if k in _IDENTITY
    }
    _resolve_identity(merged)
    patch.update({k: merged[k] for k in _IDENTITY if merged[k] != getattr(client, k)})
    for key, value in patch.items():
        setattr(client, key, value)
    try:
        await ctx.session.flush()
    except IntegrityError as exc:
        if violated(exc, "ux_clients_name"):
            raise field_errors({"name": "A client with this name already exists"}) from exc
        raise
    out = _out(client)
    await ctx.session.commit()
    return out


async def set_client_status(ctx: TenantContext, client_id: uuid.UUID, status: str) -> ClientOut:
    client = await _get(ctx, client_id)
    client.status = status
    await ctx.session.flush()
    out = _out(client)
    await ctx.session.commit()
    return out


async def delete_client(ctx: TenantContext, client_id: uuid.UUID) -> None:
    client = await _get(ctx, client_id)
    try:
        await ctx.session.delete(client)
        await ctx.session.flush()
    except IntegrityError as exc:
        raise AppError(
            409, "has_dependents", "This client has projects. Archive it instead of deleting."
        ) from exc
    await ctx.session.commit()


# --- contacts --------------------------------------------------------------------------


async def list_contacts(ctx: TenantContext, client_id: uuid.UUID) -> list[ContactOut]:
    await _get(ctx, client_id)
    rows = (
        (
            await ctx.session.execute(
                select(Contact)
                .where(Contact.client_id == client_id, Contact.org_id == ctx.org_id)
                .order_by(Contact.is_primary.desc(), Contact.name, Contact.id)
            )
        )
        .scalars()
        .all()
    )
    return [ContactOut.model_validate(c, from_attributes=True) for c in rows]


async def _clear_primary(ctx: TenantContext, client_id: uuid.UUID, keep: uuid.UUID | None) -> None:
    stmt = update(Contact).where(Contact.client_id == client_id, Contact.org_id == ctx.org_id)
    if keep is not None:
        stmt = stmt.where(Contact.id != keep)
    await ctx.session.execute(stmt.values(is_primary=False))


async def create_contact(
    ctx: TenantContext, client_id: uuid.UUID, body: ContactCreate
) -> ContactOut:
    await _get(ctx, client_id)
    if body.is_primary:
        await _clear_primary(ctx, client_id, None)
    contact = Contact(org_id=ctx.org_id, client_id=client_id, **body.model_dump())
    ctx.session.add(contact)
    await ctx.session.flush()
    out = ContactOut.model_validate(contact, from_attributes=True)
    await ctx.session.commit()
    return out


async def _get_contact(ctx: TenantContext, client_id: uuid.UUID, contact_id: uuid.UUID) -> Contact:
    row = (
        await ctx.session.execute(
            select(Contact).where(
                Contact.id == contact_id,
                Contact.client_id == client_id,
                Contact.org_id == ctx.org_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise not_found()
    return row


async def update_contact(
    ctx: TenantContext, client_id: uuid.UUID, contact_id: uuid.UUID, body: ContactPatch
) -> ContactOut:
    contact = await _get_contact(ctx, client_id, contact_id)
    patch = body.model_dump(exclude_unset=True)
    if "name" in patch and patch["name"] is None:
        raise field_errors({"name": "Name cannot be empty"})
    if patch.get("is_primary"):
        await _clear_primary(ctx, client_id, contact_id)
    if patch.get("is_primary") is None:
        patch.pop("is_primary", None)
    for key, value in patch.items():
        setattr(contact, key, value)
    await ctx.session.flush()
    out = ContactOut.model_validate(contact, from_attributes=True)
    await ctx.session.commit()
    return out


async def delete_contact(ctx: TenantContext, client_id: uuid.UUID, contact_id: uuid.UUID) -> None:
    await _get_contact(ctx, client_id, contact_id)
    await ctx.session.execute(
        delete(Contact).where(Contact.id == contact_id, Contact.org_id == ctx.org_id)
    )
    await ctx.session.commit()
