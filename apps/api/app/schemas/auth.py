import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import StrictModel

Role = Literal["owner", "admin", "finance", "project_manager", "viewer"]
Password = Field(min_length=6, max_length=128)


class SignupRequest(StrictModel):
    email: EmailStr
    password: str = Password
    full_name: str = Field(min_length=1, max_length=200)
    org_name: str = Field(min_length=1, max_length=200)


class LoginRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class AcceptInviteRequest(StrictModel):
    token: str = Field(min_length=20, max_length=200)
    # New accounts set it, existing accounts prove identity with it.
    password: str = Password
    full_name: str | None = Field(default=None, min_length=1, max_length=200)


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int


class MembershipOut(BaseModel):
    org_id: uuid.UUID
    org_name: str
    org_slug: str
    role: Role
    status: Literal["active", "suspended"]
    # The whole organization is suspended by the platform, whatever the member's own status.
    org_suspended: bool


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str


class MeResponse(BaseModel):
    user: UserOut
    memberships: list[MembershipOut]
    is_superadmin: bool
