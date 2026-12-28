import logging
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import set_context
from app.core.config import Settings
from app.core.errors import AppError, unauthorized
from app.core.security import (
    create_access_token,
    hash_password,
    new_opaque_token,
    sha256_hex,
    verify_password,
)
from app.models.tenancy import (
    Invitation,
    Membership,
    Organization,
    OrgSuspension,
    PlatformAdmin,
    RefreshToken,
    User,
)
from app.schemas.auth import MembershipOut, MeResponse, UserOut
from app.services import audit

log = logging.getLogger(__name__)


class Tokens:
    """Result of a successful authentication: tokens for the response and cookie."""

    def __init__(self, access_token: str, refresh_token: str, expires_in: int) -> None:
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.expires_in = expires_in


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40]
    return base or "org"


async def _issue_session(
    s: AsyncSession, settings: Settings, user_id: uuid.UUID, family_id: uuid.UUID | None = None
) -> tuple[Tokens, RefreshToken]:
    raw = new_opaque_token()
    row = RefreshToken(
        user_id=user_id,
        family_id=family_id or uuid.uuid4(),
        token_hash=sha256_hex(raw),
        expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_ttl_days),
    )
    s.add(row)
    await s.flush()
    return (
        Tokens(create_access_token(settings, user_id), raw, settings.access_token_ttl_minutes * 60),
        row,
    )


def _audit_membership_created(
    s: AsyncSession, org_id: uuid.UUID, actor_id: uuid.UUID, m: Membership
) -> None:
    audit.record(
        s,
        org_id=org_id,
        actor_id=actor_id,
        entity_type="membership",
        entity_id=m.id,
        action="create",
        changes=audit.snapshot({"role": m.role, "status": m.status}, ("role", "status"), "new"),
    )


async def signup(
    s: AsyncSession, settings: Settings, *, email: str, password: str, full_name: str, org_name: str
) -> Tokens:
    pw_hash = await hash_password(password)
    user = User(email=email.strip(), password_hash=pw_hash, full_name=full_name.strip())
    s.add(user)
    try:
        await s.flush()
    except IntegrityError as exc:
        raise AppError(409, "email_taken", "An account with this email already exists") from exc

    # The database generates the id; it is set as the current org before the insert so the
    # INSERT policy (id = current org) passes without any RLS bypass.
    org_id = (await s.execute(text("SELECT gen_random_uuid()"))).scalar_one()
    await set_context(s, user_id=user.id, org_id=org_id)
    slug = f"{_slugify(org_name)}-{secrets.token_hex(3)}"
    s.add(Organization(id=org_id, name=org_name.strip(), slug=slug))
    await s.flush()
    owner = Membership(org_id=org_id, user_id=user.id, role="owner", status="active")
    s.add(owner)
    await s.flush()
    _audit_membership_created(s, org_id, user.id, owner)
    session, _ = await _issue_session(s, settings, user.id)
    await s.commit()
    return session


async def login(s: AsyncSession, settings: Settings, *, email: str, password: str) -> Tokens:
    user = (await s.execute(select(User).where(User.email == email.strip()))).scalar_one_or_none()
    ok = await verify_password(user.password_hash if user else None, password)
    if user is None or not ok or not user.is_active:
        raise AppError(401, "invalid_credentials", "Invalid email or password")
    session, _ = await _issue_session(s, settings, user.id)
    await s.commit()
    return session


async def refresh(s: AsyncSession, settings: Settings, raw_token: str | None) -> Tokens:
    if not raw_token:
        raise unauthorized("Invalid refresh token")
    row = (
        await s.execute(
            select(RefreshToken)
            .where(RefreshToken.token_hash == sha256_hex(raw_token))
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None:
        raise unauthorized("Invalid refresh token")
    now = datetime.now(UTC)
    if row.revoked_at is not None:
        # A rotated or logged-out token came back: assume theft and kill the whole family.
        await s.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await s.commit()
        log.warning("refresh token reuse detected")
        raise unauthorized("Invalid refresh token")
    if row.expires_at <= now:
        raise unauthorized("Invalid refresh token")
    active = (
        await s.execute(select(User.is_active).where(User.id == row.user_id))
    ).scalar_one_or_none()
    if not active:
        raise unauthorized("Invalid refresh token")
    session, new_row = await _issue_session(s, settings, row.user_id, row.family_id)
    row.revoked_at = now
    row.replaced_by = new_row.id
    await s.commit()
    return session


async def logout(s: AsyncSession, raw_token: str | None) -> None:
    if not raw_token:
        return
    row = (
        await s.execute(
            select(RefreshToken).where(RefreshToken.token_hash == sha256_hex(raw_token))
        )
    ).scalar_one_or_none()
    if row is not None:
        await s.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        await s.commit()


async def accept_invite(
    s: AsyncSession,
    settings: Settings,
    *,
    token: str,
    password: str,
    full_name: str | None,
) -> Tokens:
    invalid = AppError(400, "invalid_invitation", "This invitation is invalid or has expired")
    # Token format is "<org_id>.<secret>": the org id selects the tenant for RLS and is not secret.
    org_part, _, secret_part = token.partition(".")
    try:
        org_id = uuid.UUID(org_part)
    except ValueError as exc:
        raise invalid from exc
    if not secret_part:
        raise invalid
    await set_context(s, org_id=org_id)
    # Atomic single use: only one concurrent caller gets a row back.
    inv = (
        await s.execute(
            update(Invitation)
            .where(
                Invitation.token_hash == sha256_hex(token),
                Invitation.accepted_at.is_(None),
                Invitation.expires_at > datetime.now(UTC),
            )
            .values(accepted_at=datetime.now(UTC))
            .returning(Invitation.email, Invitation.role)
        )
    ).first()
    if inv is None:
        raise invalid
    email, role = inv

    user = (await s.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is None:
        if not full_name:
            raise AppError(422, "full_name_required", "Full name is required for a new account")
        user = User(email=email, password_hash=await hash_password(password), full_name=full_name)
        s.add(user)
        await s.flush()
    elif not await verify_password(user.password_hash, password) or not user.is_active:
        raise AppError(401, "invalid_credentials", "Invalid email or password")

    await set_context(s, user_id=user.id)
    exists = (
        await s.execute(
            select(Membership.id).where(Membership.org_id == org_id, Membership.user_id == user.id)
        )
    ).first()
    if exists:
        raise AppError(409, "already_member", "This account is already a member")
    member = Membership(org_id=org_id, user_id=user.id, role=role, status="active")
    s.add(member)
    await s.flush()
    _audit_membership_created(s, org_id, user.id, member)
    session, _ = await _issue_session(s, settings, user.id)
    await s.commit()
    return session


async def me(s: AsyncSession, user_id: uuid.UUID) -> MeResponse:
    user = (await s.execute(select(User).where(User.id == user_id))).scalar_one()
    rows = (
        await s.execute(
            select(Membership, Organization, OrgSuspension.org_id.label("suspended"))
            .join(Organization, Organization.id == Membership.org_id)
            .outerjoin(OrgSuspension, OrgSuspension.org_id == Membership.org_id)
            .where(Membership.user_id == user_id)
            .order_by(Organization.name, Organization.id)
        )
    ).all()
    is_superadmin = await s.scalar(
        select(PlatformAdmin.user_id).where(PlatformAdmin.user_id == user_id)
    )
    return MeResponse(
        is_superadmin=is_superadmin is not None,
        user=UserOut(id=user.id, email=user.email, full_name=user.full_name),
        memberships=[
            MembershipOut(
                org_id=m.org_id,
                org_name=o.name,
                org_slug=o.slug,
                role=m.role,
                status=m.status,
                org_suspended=suspended is not None,
            )
            for m, o, suspended in rows
        ],
    )
