import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import forbidden, not_found, unauthorized
from app.core.logging import org_id_var
from app.core.permissions import PERMISSION_ROLES, has_permission
from app.core.ratelimit import RateLimiter
from app.core.security import decode_access_token

_bearer = HTTPBearer(auto_error=False)
SettingsDep = Annotated[Settings, Depends(get_settings)]


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session:
        yield session  # closing without commit rolls back


SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_limiter(request: Request) -> RateLimiter:
    return RateLimiter(request.app.state.redis)


LimiterDep = Annotated[RateLimiter, Depends(get_limiter)]


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def set_context(
    session: AsyncSession, *, user_id: uuid.UUID | None = None, org_id: uuid.UUID | None = None
) -> None:
    """Transaction-local, so a pooled connection never carries a tenant into the next request."""
    if user_id is not None:
        await session.execute(
            text("SELECT set_config('app.current_user', :v, true)"), {"v": str(user_id)}
        )
    if org_id is not None:
        await session.execute(
            text("SELECT set_config('app.current_org', :v, true)"), {"v": str(org_id)}
        )


@dataclass(frozen=True)
class UserContext:
    session: AsyncSession
    user_id: uuid.UUID


async def user_context(
    session: SessionDep,
    settings: SettingsDep,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> UserContext:
    if creds is None:
        raise unauthorized()
    user_id = decode_access_token(settings, creds.credentials)
    active = (
        await session.execute(text("SELECT is_active FROM users WHERE id = :id"), {"id": user_id})
    ).scalar_one_or_none()
    if not active:
        raise unauthorized("Invalid or expired token")
    await set_context(session, user_id=user_id)
    return UserContext(session=session, user_id=user_id)


@dataclass(frozen=True)
class TenantContext:
    session: AsyncSession
    user_id: uuid.UUID
    org_id: uuid.UUID
    role: str
    # (key, request hash) when the caller sent an Idempotency-Key; see services/idempotency.py.
    idem: tuple[str, str] | None = None


async def tenant_context(
    org_id: uuid.UUID, ctx: Annotated[UserContext, Depends(user_context)]
) -> TenantContext:
    # Visible under RLS because a user can always read their own memberships.
    role = (
        await ctx.session.execute(
            text(
                "SELECT role FROM memberships "
                "WHERE org_id = :org AND user_id = :u AND status = 'active'"
            ),
            {"org": org_id, "u": ctx.user_id},
        )
    ).scalar_one_or_none()
    if role is None:
        raise not_found()  # missing and foreign organizations look identical
    await set_context(ctx.session, org_id=org_id)
    org_id_var.set(str(org_id))
    return TenantContext(session=ctx.session, user_id=ctx.user_id, org_id=org_id, role=role)


TenantDep = Annotated[TenantContext, Depends(tenant_context)]


def require(permission: str) -> Any:
    if permission not in PERMISSION_ROLES:
        raise ValueError(f"unknown permission {permission}")

    async def checker(ctx: TenantDep) -> TenantContext:
        if not has_permission(ctx.role, permission):
            raise forbidden()
        return ctx

    return Depends(checker)
