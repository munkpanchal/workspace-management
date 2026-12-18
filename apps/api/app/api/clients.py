import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from app.api.deps import TenantContext, require
from app.schemas.clients import (
    ClientCreate,
    ClientOut,
    ClientPatch,
    ContactCreate,
    ContactOut,
    ContactPatch,
)
from app.schemas.common import Page
from app.services import clients as svc

router = APIRouter(prefix="/orgs/{org_id}", tags=["clients"])
Read = Annotated[TenantContext, require("client:read")]
Write = Annotated[TenantContext, require("client:write")]


@router.get("/clients", operation_id="listClients")
async def list_clients(
    ctx: Read,
    q: Annotated[str | None, Query(max_length=100)] = None,
    status: Literal["active", "archived"] | None = None,
    sort: Annotated[str | None, Query(max_length=30)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[ClientOut]:
    return await svc.list_clients(ctx, q=q, status=status, sort=sort, page=page, limit=limit)


@router.post("/clients", operation_id="createClient", status_code=201)
async def create_client(body: ClientCreate, ctx: Write) -> ClientOut:
    return await svc.create_client(ctx, body)


@router.get("/clients/{client_id}", operation_id="getClient")
async def get_client(client_id: uuid.UUID, ctx: Read) -> ClientOut:
    return await svc.get_client(ctx, client_id)


@router.patch("/clients/{client_id}", operation_id="updateClient")
async def update_client(client_id: uuid.UUID, body: ClientPatch, ctx: Write) -> ClientOut:
    return await svc.update_client(ctx, client_id, body)


@router.delete("/clients/{client_id}", operation_id="deleteClient", status_code=204)
async def delete_client(client_id: uuid.UUID, ctx: Write) -> Response:
    await svc.delete_client(ctx, client_id)
    return Response(status_code=204)


@router.post("/clients/{client_id}/archive", operation_id="archiveClient")
async def archive_client(client_id: uuid.UUID, ctx: Write) -> ClientOut:
    return await svc.set_client_status(ctx, client_id, "archived")


@router.post("/clients/{client_id}/unarchive", operation_id="unarchiveClient")
async def unarchive_client(client_id: uuid.UUID, ctx: Write) -> ClientOut:
    return await svc.set_client_status(ctx, client_id, "active")


@router.get("/clients/{client_id}/contacts", operation_id="listContacts")
async def list_contacts(client_id: uuid.UUID, ctx: Read) -> list[ContactOut]:
    return await svc.list_contacts(ctx, client_id)


@router.post("/clients/{client_id}/contacts", operation_id="createContact", status_code=201)
async def create_contact(client_id: uuid.UUID, body: ContactCreate, ctx: Write) -> ContactOut:
    return await svc.create_contact(ctx, client_id, body)


@router.patch("/clients/{client_id}/contacts/{contact_id}", operation_id="updateContact")
async def update_contact(
    client_id: uuid.UUID, contact_id: uuid.UUID, body: ContactPatch, ctx: Write
) -> ContactOut:
    return await svc.update_contact(ctx, client_id, contact_id, body)


@router.delete(
    "/clients/{client_id}/contacts/{contact_id}", operation_id="deleteContact", status_code=204
)
async def delete_contact(client_id: uuid.UUID, contact_id: uuid.UUID, ctx: Write) -> Response:
    await svc.delete_contact(ctx, client_id, contact_id)
    return Response(status_code=204)
