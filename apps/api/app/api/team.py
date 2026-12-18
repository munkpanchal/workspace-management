import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import LimiterDep, SettingsDep, TenantContext, require
from app.schemas.team import InvitationCreate, InvitationOut, MemberOut, MemberPage, MemberPatch
from app.services import team as svc

router = APIRouter(prefix="/orgs/{org_id}", tags=["team"])
ManageDep = Annotated[TenantContext, require("member:manage")]


@router.get("/members", operation_id="listMembers")
async def list_members(
    ctx: ManageDep,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> MemberPage:
    return await svc.list_members(ctx, page, limit)


@router.patch("/members/{member_id}", operation_id="updateMember")
async def update_member(member_id: uuid.UUID, body: MemberPatch, ctx: ManageDep) -> MemberOut:
    return await svc.update_member(ctx, member_id, body)


@router.post("/invitations", operation_id="createInvitation", status_code=201)
async def create_invitation(
    body: InvitationCreate, ctx: ManageDep, settings: SettingsDep, limiter: LimiterDep
) -> InvitationOut:
    await limiter.hit(f"org:{ctx.org_id}:rl:invite:{ctx.user_id}", settings.rl_invite_user)
    return await svc.create_invitation(ctx, settings, email=body.email, role=body.role)
