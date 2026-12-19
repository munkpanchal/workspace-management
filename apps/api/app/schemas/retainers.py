import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.schemas.common import StrictModel
from app.schemas.projects import MAX_PAISE, Name

RetainerStatus = Literal["active", "paused", "ended"]
PeriodState = Literal["billed", "skipped", "missed", "due"]
Sac = Annotated[str | None, Field(pattern=r"^[0-9]{4,8}$")]


class RetainerCreate(StrictModel):
    client_id: uuid.UUID
    project_id: uuid.UUID | None = None
    title: Name
    monthly_amount_paise: Annotated[int, Field(gt=0, le=MAX_PAISE)]
    gst_rate_bps: Annotated[int, Field(ge=0, le=10000)]
    sac_code: Sac = None
    billing_day: Annotated[int, Field(ge=1, le=28)]
    start_date: date
    end_date: date | None = None
    auto_issue: bool = False


class RetainerPatch(StrictModel):
    """Client and status are not editable here: use pause, resume and end."""

    project_id: uuid.UUID | None = None
    title: Name | None = None
    monthly_amount_paise: Annotated[int, Field(gt=0, le=MAX_PAISE)] | None = None
    gst_rate_bps: Annotated[int, Field(ge=0, le=10000)] | None = None
    sac_code: Sac = None
    billing_day: Annotated[int, Field(ge=1, le=28)] | None = None
    start_date: date | None = None
    end_date: date | None = None
    auto_issue: bool | None = None


class RetainerOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    client_name: str
    project_id: uuid.UUID | None
    title: str
    monthly_amount_paise: int
    gst_rate_bps: int
    sac_code: str | None
    billing_day: int
    start_date: date
    end_date: date | None
    status: RetainerStatus
    auto_issue: bool
    periods_billed: int
    created_at: datetime


class PeriodOut(BaseModel):
    period_start: date
    state: PeriodState
    invoice_id: uuid.UUID | None = None
    invoice_number: str | None = None
    invoice_status: str | None = None


class MissedPeriod(BaseModel):
    retainer_id: uuid.UUID
    retainer_title: str
    client_id: uuid.UUID
    client_name: str
    period_start: date


class MissedOut(BaseModel):
    items: list[MissedPeriod]


class BillOut(BaseModel):
    invoice_id: uuid.UUID
