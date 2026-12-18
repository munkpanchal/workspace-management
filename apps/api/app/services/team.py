import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select

from app.api.deps import TenantContext
from app.core.config import Settings
from app.core.errors import AppError, forbidden, not_found
from app.core.security import new_opaque_token, sha256_hex
from app.models.tenancy import Invitation, Membership, User
from app.schemas.team import InvitationOut, MemberOut, MemberPage, MemberPatch
from app.services import audit


def _member_out(m: Membership, u: User) -> MemberOut:
    return MemberOut(
        id=m.id,
        user_id=u.id,
        email=u.email,
        full_name=u.full_name,
        role=m.role,
        status=m.status,
        created_at=m.created_at,
    )


async def list_members(ctx: TenantContext, page: int, limit: int) -> MemberPage:
    s = ctx.session
    total = (
        await s.execute(
            select(func.count()).select_from(Membership).where(Membership.org_id == ctx.org_id)
        )
    ).scalar_one()
    rows = (
        await s.execute(
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(Membership.org_id == ctx.org_id)
            .order_by(Membership.created_at, Membership.id)
            .limit(limit)
            .offset((page - 1) * limit)
        )
    ).all()
    return MemberPage(
        items=[_member_out(m, u) for m, u in rows], total=total, page=page, limit=limit
    )


async def update_member(ctx: TenantContext, member_id: uuid.UUID, patch: MemberPatch) -> MemberOut:
    s = ctx.session
    # Lock every active owner row first so concurrent demotions serialize and the
    # last-owner check below sees committed state.
    owners = (
        (
            await s.execute(
                select(Membership.id)
                .where(
                    Membership.org_id == ctx.org_id,
                    Membership.role == "owner",
                    Membership.status == "active",
                )
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    target = (
        await s.execute(
            select(Membership)
            .where(Membership.id == member_id, Membership.org_id == ctx.org_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if target is None:
        raise not_found()

    new_role = patch.role or target.role
    new_status = patch.status or target.status
    # Only an owner may touch owner rows or grant ownership.
    if ctx.role != "owner" and (target.role == "owner" or new_role == "owner"):
        raise forbidden()

    was_active_owner = target.role == "owner" and target.status == "active"
    still_active_owner = new_role == "owner" and new_status == "active"
    if was_active_owner and not still_active_owner and len(owners) <= 1:
        raise AppError(409, "last_owner", "An organization must keep at least one active owner")

    before = {"role": target.role, "status": target.status}
    target.role = new_role
    target.status = new_status
    await s.flush()
    changes = audit.diff(before, {"role": new_role, "status": new_status}, ("role", "status"))
    if changes:
        audit.record(
            s,
            org_id=ctx.org_id,
            actor_id=ctx.user_id,
            entity_type="membership",
            entity_id=target.id,
            action="update",
            changes=changes,
        )
    user = (await s.execute(select(User).where(User.id == target.user_id))).scalar_one()
    out = _member_out(target, user)
    await s.commit()
    return out


async def create_invitation(
    ctx: TenantContext, settings: Settings, *, email: str, role: str
) -> InvitationOut:
    s = ctx.session
    if role == "owner" and ctx.role != "owner":
        raise forbidden()
    already = (
        await s.execute(
            select(Membership.id)
            .join(User, User.id == Membership.user_id)
            .where(Membership.org_id == ctx.org_id, User.email == email)
        )
    ).first()
    if already:
        raise AppError(409, "already_member", "This person is already a member")
    # Re-inviting replaces any pending invitation so only the newest token works.
    await s.execute(
        delete(Invitation).where(
            Invitation.org_id == ctx.org_id,
            Invitation.email == email,
            Invitation.accepted_at.is_(None),
        )
    )
    token = f"{ctx.org_id}.{new_opaque_token()}"
    expires = datetime.now(UTC) + timedelta(days=settings.invitation_ttl_days)
    inv = Invitation(
        org_id=ctx.org_id,
        email=email,
        role=role,
        token_hash=sha256_hex(token),
        expires_at=expires,
        invited_by=ctx.user_id,
    )
    s.add(inv)
    await s.flush()
    out = InvitationOut(id=inv.id, email=email, role=role, expires_at=expires, token=token)
    await s.commit()
    return out
