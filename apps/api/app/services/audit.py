import uuid
from collections.abc import Iterable, Mapping
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import request_id_var
from app.models.agency import AuditLog

# Values that must never be written to the log, even if a caller passes the field by mistake.
_NEVER = frozenset(
    {"password", "password_hash", "token", "token_hash", "access_token", "refresh_token"}
)
MASKED = "[changed]"


def diff(
    old: Mapping[str, Any],
    new: Mapping[str, Any],
    fields: Iterable[str],
    masked: Iterable[str] = (),
) -> dict[str, dict[str, Any]]:
    """Changed fields only, as {field: {"old": x, "new": y}}; masked fields hide their values."""
    hide = set(masked)
    out: dict[str, dict[str, Any]] = {}
    for f in fields:
        if f in _NEVER or old.get(f) == new.get(f):
            continue
        out[f] = (
            {"old": MASKED, "new": MASKED} if f in hide else {"old": old.get(f), "new": new.get(f)}
        )
    return out


def snapshot(
    values: Mapping[str, Any], fields: Iterable[str], side: str
) -> dict[str, dict[str, Any]]:
    """For create ("new") and delete ("old"): every listed field with a value."""
    return {
        f: {side: values.get(f)} for f in fields if f not in _NEVER and values.get(f) is not None
    }


def record(
    session: AsyncSession,
    *,
    org_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    entity_type: str,
    entity_id: uuid.UUID,
    action: str,
    changes: Mapping[str, Any],
) -> None:
    """Added to the caller's session, so it commits or rolls back with the change itself."""
    session.add(
        AuditLog(
            org_id=org_id,
            actor_user_id=actor_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            changes=jsonable_encoder(dict(changes)),
            request_id=request_id_var.get(),
        )
    )
