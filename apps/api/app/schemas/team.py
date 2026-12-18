import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.auth import Role
from app.schemas.common import StrictModel


class MemberOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    role: Role
    status: Literal["active", "suspended"]
    created_at: datetime


class MemberPage(BaseModel):
    items: list[MemberOut]
    total: int
    page: int
    limit: int


class MemberPatch(StrictModel):
    role: Role | None = None
    status: Literal["active", "suspended"] | None = None


class InvitationCreate(StrictModel):
    email: EmailStr
    role: Role


class InvitationOut(BaseModel):
    id: uuid.UUID
    email: str
    role: Role
    expires_at: datetime
    # Shown once. Email delivery arrives in Phase 3.
    token: str = Field(description="Single-use invitation token")
