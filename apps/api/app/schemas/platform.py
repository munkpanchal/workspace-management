import uuid
from datetime import datetime

from pydantic import BaseModel


class PlatformOrgOut(BaseModel):
    id: uuid.UUID
    name: str
    created_at: datetime
    member_count: int
    owner_emails: list[str]
    suspended_at: datetime | None
