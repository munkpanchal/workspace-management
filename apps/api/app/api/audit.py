import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import TenantContext, require
from app.schemas.audit import AuditPage
from app.services import audit_feed as svc

router = APIRouter(prefix="/orgs/{org_id}", tags=["audit"])
Read = Annotated[TenantContext, require("audit:read")]


@router.get("/audit-log", operation_id="listAuditLog")
async def list_audit_log(
    ctx: Read,
    entity_type: Annotated[str | None, Query(max_length=50)] = None,
    entity_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> AuditPage:
    return await svc.list_audit(
        ctx,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
        date_from=date_from,
        date_to=date_to,
        cursor=cursor,
        limit=limit,
    )
