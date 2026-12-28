import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field

from app.schemas.common import OptStr, StrictModel

BillingType = Literal["fixed", "retainer"]
ProjectStatus = Literal["active", "on_hold", "completed", "cancelled"]
CostCategory = Literal["freelancer", "vendor", "tool", "other"]
MAX_PAISE = 10**13  # 100 billion rupees: far beyond any company, well inside BIGINT


def _code(value: object) -> object:
    return value.strip().upper() if isinstance(value, str) else value


Code = Annotated[str, BeforeValidator(_code), Field(pattern=r"^[A-Z0-9][A-Z0-9._-]{1,19}$")]
Name = Annotated[str, Field(min_length=1, max_length=200)]
Paise = Annotated[int, Field(ge=0, le=MAX_PAISE)]


class ProjectCreate(StrictModel):
    client_id: uuid.UUID
    code: Code
    name: Name
    billing_type: BillingType
    status: ProjectStatus = "active"
    budget_paise: Paise = 0
    start_date: date | None = None
    end_date: date | None = None


class ProjectPatch(StrictModel):
    name: Name | None = None
    billing_type: BillingType | None = None
    status: ProjectStatus | None = None
    budget_paise: Paise | None = None
    start_date: date | None = None
    end_date: date | None = None


class ProjectOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    client_name: str
    code: str
    name: str
    billing_type: BillingType
    status: ProjectStatus
    budget_paise: int
    start_date: date | None
    end_date: date | None
    created_at: datetime
    # Present only for roles with cost:read. Absent, not null, otherwise.
    cost_total_paise: int | None = None


class CostCreate(StrictModel):
    vendor_name: Name
    category: CostCategory
    description: OptStr = Field(default=None, max_length=500)
    amount_paise: Annotated[int, Field(gt=0, le=MAX_PAISE)]
    incurred_on: date


class CostPatch(StrictModel):
    vendor_name: Name | None = None
    category: CostCategory | None = None
    description: OptStr = Field(default=None, max_length=500)
    amount_paise: Annotated[int, Field(gt=0, le=MAX_PAISE)] | None = None
    incurred_on: date | None = None


class CostOut(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    vendor_name: str
    category: CostCategory
    description: str | None
    amount_paise: int
    incurred_on: date
    created_by: uuid.UUID
    created_at: datetime
