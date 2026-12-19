import uuid
from typing import Annotated

from fastapi import APIRouter

from app.api.deps import TenantContext, require
from app.schemas.reports import AgingReport
from app.services import reports as svc

router = APIRouter(prefix="/orgs/{org_id}/reports", tags=["reports"])
Read = Annotated[TenantContext, require("report:read")]


@router.get("/aging", operation_id="getAgingReport")
async def aging(ctx: Read, client_id: uuid.UUID | None = None) -> AgingReport:
    return await svc.aging(ctx, client_id)
