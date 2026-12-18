import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import OptStr, OptUpper, StrictModel

Name = Annotated[str, Field(min_length=1, max_length=200)]
Terms = Annotated[int | None, Field(ge=0, le=365)]
TdsRate = Annotated[int | None, Field(ge=0, le=10000)]


class ClientCreate(StrictModel):
    name: Name
    legal_name: OptStr = Field(default=None, max_length=200)
    gstin: OptUpper = Field(default=None, max_length=15)
    pan: OptUpper = Field(default=None, max_length=10)
    state_code: OptStr = Field(default=None, max_length=2)
    billing_address: OptStr = Field(default=None, max_length=1000)
    email: EmailStr | None = None
    payment_terms_days: Terms = None
    default_tds_section: OptStr = Field(default=None, max_length=50)
    default_tds_rate_bps: TdsRate = None


class ClientPatch(StrictModel):
    """Only fields present in the body change; an explicit null clears an optional field."""

    name: Name | None = None
    legal_name: OptStr = Field(default=None, max_length=200)
    gstin: OptUpper = Field(default=None, max_length=15)
    pan: OptUpper = Field(default=None, max_length=10)
    state_code: OptStr = Field(default=None, max_length=2)
    billing_address: OptStr = Field(default=None, max_length=1000)
    email: EmailStr | None = None
    payment_terms_days: Terms = None
    default_tds_section: OptStr = Field(default=None, max_length=50)
    default_tds_rate_bps: TdsRate = None


class ClientOut(BaseModel):
    id: uuid.UUID
    name: str
    legal_name: str | None
    gstin: str | None
    pan: str | None
    state_code: str | None
    billing_address: str | None
    email: str | None
    status: Literal["active", "archived"]
    payment_terms_days: int | None
    default_tds_section: str | None
    default_tds_rate_bps: int | None
    created_at: datetime
    updated_at: datetime


class ContactCreate(StrictModel):
    name: Name
    email: EmailStr | None = None
    phone: OptStr = Field(default=None, max_length=30)
    is_primary: bool = False


class ContactPatch(StrictModel):
    name: Name | None = None
    email: EmailStr | None = None
    phone: OptStr = Field(default=None, max_length=30)
    is_primary: bool | None = None


class ContactOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    name: str
    email: str | None
    phone: str | None
    is_primary: bool
    created_at: datetime
