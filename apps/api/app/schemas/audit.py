import uuid
from datetime import datetime

from pydantic import BaseModel


class ActorOut(BaseModel):
    id: uuid.UUID
    full_name: str | None
    email: str | None


class AuditEntryOut(BaseModel):
    id: int
    created_at: datetime
    action: str
    entity_type: str
    entity_id: uuid.UUID
    actor: ActorOut | None
    changes: dict[str, object]
    request_id: str | None


class AuditPage(BaseModel):
    items: list[AuditEntryOut]
    next_cursor: str | None
