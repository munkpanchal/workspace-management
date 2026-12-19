import base64
import binascii
import uuid
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select, tuple_

from app.api.deps import TenantContext
from app.domain.numbering import IST
from app.models.agency import AuditLog
from app.models.tenancy import User
from app.schemas.audit import ActorOut, AuditEntryOut, AuditPage
from app.services.common import field_error


def _encode(created_at: datetime, row_id: int) -> str:
    return base64.urlsafe_b64encode(f"{created_at.isoformat()}|{row_id}".encode()).decode()


def _decode(cursor: str) -> tuple[datetime, int]:
    try:
        stamp, row_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        return datetime.fromisoformat(stamp), int(row_id)
    except (ValueError, binascii.Error, UnicodeDecodeError):
        raise field_error("cursor", "Invalid cursor") from None


def _ist_day_start(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=IST).astimezone(UTC)


async def list_audit(
    ctx: TenantContext,
    *,
    entity_type: str | None,
    entity_id: uuid.UUID | None,
    actor_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
    cursor: str | None,
    limit: int,
) -> AuditPage:
    """Newest first with a keyset cursor, so a long log pages without OFFSET."""
    cond = [AuditLog.org_id == ctx.org_id]
    if entity_type:
        cond.append(AuditLog.entity_type == entity_type)
    if entity_id:
        cond.append(AuditLog.entity_id == entity_id)
    if actor_id:
        cond.append(AuditLog.actor_user_id == actor_id)
    if date_from:
        cond.append(AuditLog.created_at >= _ist_day_start(date_from))
    if date_to:
        cond.append(AuditLog.created_at < _ist_day_start(date_to) + timedelta(days=1))
    if cursor:
        stamp, row_id = _decode(cursor)
        cond.append(tuple_(AuditLog.created_at, AuditLog.id) < tuple_(stamp, row_id))
    rows = (
        await ctx.session.execute(
            select(AuditLog, User.full_name, User.email)
            .outerjoin(User, User.id == AuditLog.actor_user_id)
            .where(*cond)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(limit + 1)
        )
    ).all()
    page = rows[:limit]
    items = [
        AuditEntryOut(
            id=r.AuditLog.id,
            created_at=r.AuditLog.created_at,
            action=r.AuditLog.action,
            entity_type=r.AuditLog.entity_type,
            entity_id=r.AuditLog.entity_id,
            actor=None
            if r.AuditLog.actor_user_id is None
            else ActorOut(id=r.AuditLog.actor_user_id, full_name=r.full_name, email=r.email),
            changes=r.AuditLog.changes,
            request_id=r.AuditLog.request_id,
        )
        for r in page
    ]
    last = page[-1].AuditLog if len(rows) > limit else None
    return AuditPage(items=items, next_cursor=_encode(last.created_at, last.id) if last else None)
