import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import UserContext, superadmin_context
from app.schemas.common import Page
from app.schemas.platform import PlatformOrgOut
from app.services import platform as svc

router = APIRouter(prefix="/platform", tags=["platform"])

SuperadminDep = Annotated[UserContext, Depends(superadmin_context)]


@router.get("/organizations", operation_id="listPlatformOrganizations")
async def list_organizations(
    ctx: SuperadminDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[PlatformOrgOut]:
    return await svc.list_orgs(ctx.session, q=q, page=page, limit=limit)


@router.post("/organizations/{org_id}/suspend", operation_id="suspendOrganization", status_code=204)
async def suspend(org_id: uuid.UUID, ctx: SuperadminDep) -> None:
    await svc.set_suspended(ctx.session, org_id, True)


@router.post(
    "/organizations/{org_id}/reactivate", operation_id="reactivateOrganization", status_code=204
)
async def reactivate(org_id: uuid.UUID, ctx: SuperadminDep) -> None:
    await svc.set_suspended(ctx.session, org_id, False)
