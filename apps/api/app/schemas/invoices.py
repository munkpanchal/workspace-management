import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import OptStr, StrictModel
from app.schemas.projects import MAX_PAISE

InvoiceStatus = Literal["draft", "issued", "void"]
TaxMode = Literal["intra", "inter"]


class LineIn(StrictModel):
    project_id: uuid.UUID | None = None
    period_start: date | None = None
    description: Annotated[str, Field(min_length=1, max_length=500)]
    sac_code: Annotated[str | None, Field(pattern=r"^[0-9]{4,8}$")] = None
    quantity: Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3)]
    unit_price_paise: Annotated[int, Field(ge=0, le=MAX_PAISE)]
    gst_rate_bps: Annotated[int, Field(ge=0, le=10000)]


class LineOut(BaseModel):
    id: uuid.UUID
    line_no: int
    project_id: uuid.UUID | None
    period_start: date | None
    description: str
    sac_code: str | None
    quantity: Decimal
    unit_price_paise: int
    taxable_paise: int
    gst_rate_bps: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int


Lines = Annotated[list[LineIn], Field(max_length=100)]
StateCode = Annotated[str, Field(pattern=r"^[0-9]{2}$")]


class InvoiceCreate(StrictModel):
    client_id: uuid.UUID
    # Defaults to the client's state; required when the client has none.
    place_of_supply_state_code: StateCode | None = None
    issue_date: date | None = None
    due_date: date | None = None
    reverse_charge: bool = False
    notes: Annotated[OptStr, Field(max_length=2000)] = None
    lines: Lines = []


class InvoicePatch(StrictModel):
    place_of_supply_state_code: StateCode | None = None
    issue_date: date | None = None
    due_date: date | None = None
    reverse_charge: bool | None = None
    notes: Annotated[OptStr, Field(max_length=2000)] = None
    # Present means "replace all lines"; absent leaves them alone.
    lines: Lines | None = None


class IssueIn(StrictModel):
    issue_date: date | None = None


class VoidIn(StrictModel):
    reason: Annotated[str, Field(min_length=3, max_length=500)]


class SendIn(StrictModel):
    to: Annotated[list[EmailStr], Field(min_length=1, max_length=5)]
    message: Annotated[OptStr, Field(max_length=2000)] = None


class InvoiceSummary(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    client_name: str
    status: InvoiceStatus
    number: str | None
    issue_date: date | None
    due_date: date | None
    subtotal_paise: int
    total_paise: int
    created_at: datetime
    # Payment data: set only for roles with payment:read, and then null for drafts and voids.
    # The routes use exclude_unset, so other roles do not receive even the keys.
    credited_paise: int | None = None
    paid_cash_paise: int | None = None
    tds_settled_paise: int | None = None
    outstanding_paise: int | None = None
    payment_status: Literal["unpaid", "partial", "paid"] | None = None
    days_overdue: int | None = None


class InvoiceOut(InvoiceSummary):
    fy_label: str | None
    place_of_supply_state_code: str
    tax_mode: TaxMode | None
    reverse_charge: bool
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    notes: str | None
    issued_at: datetime | None
    voided_at: datetime | None
    void_reason: str | None
    has_pdf: bool
    lines: list[LineOut]


class InvoicePage(BaseModel):
    items: list[InvoiceSummary]
    # Opaque; pass back as `cursor` for the next page. Null on the last page.
    next_cursor: str | None


class PdfLink(BaseModel):
    status: Literal["ready", "pending"]
    url: str | None = None
    expires_in: int | None = None
