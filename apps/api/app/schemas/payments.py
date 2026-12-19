import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import OptStr, StrictModel
from app.schemas.projects import MAX_PAISE

Method = Literal["bank_transfer", "upi", "cheque", "cash", "other"]
Paise = Annotated[int, Field(ge=0, le=MAX_PAISE)]


class AllocationIn(StrictModel):
    invoice_id: uuid.UUID
    cash_paise: Paise
    tds_paise: Paise = 0

    @model_validator(mode="after")
    def _something_to_apply(self) -> "AllocationIn":
        if self.cash_paise + self.tds_paise <= 0:
            raise ValueError("Apply some cash or TDS")
        return self


class PaymentCreate(StrictModel):
    client_id: uuid.UUID
    received_on: date
    method: Method
    reference: Annotated[OptStr, Field(max_length=100)] = None
    amount_paise: Annotated[int, Field(gt=0, le=MAX_PAISE)]
    notes: Annotated[OptStr, Field(max_length=1000)] = None
    # Optional: apply to invoices in the same request. More can be added later.
    allocations: Annotated[list[AllocationIn], Field(max_length=50)] = []


class AllocationOut(BaseModel):
    id: uuid.UUID
    invoice_id: uuid.UUID
    invoice_number: str | None
    cash_paise: int
    tds_paise: int
    created_at: datetime


class PaymentSummary(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    client_name: str
    received_on: date
    method: Method
    reference: str | None
    amount_paise: int
    allocated_paise: int
    # Cash received and not yet applied to any invoice: credit held for the client.
    unapplied_paise: int
    created_at: datetime


class PaymentOut(PaymentSummary):
    notes: str | None
    allocations: list[AllocationOut]


class PaymentPage(BaseModel):
    items: list[PaymentSummary]
    next_cursor: str | None


class CreditNoteCreate(StrictModel):
    taxable_paise: Annotated[int, Field(gt=0, le=MAX_PAISE)]
    gst_rate_bps: Annotated[int, Field(ge=0, le=10000)]
    reason: Annotated[str, Field(min_length=3, max_length=500)]
    # Credit that belongs to a project reduces that project's revenue; otherwise only the client's.
    project_id: uuid.UUID | None = None
    issue_date: date | None = None


class CreditNoteOut(BaseModel):
    id: uuid.UUID
    invoice_id: uuid.UUID
    project_id: uuid.UUID | None
    number: str
    issue_date: date
    reason: str
    gst_rate_bps: int
    taxable_paise: int
    cgst_paise: int
    sgst_paise: int
    igst_paise: int
    total_paise: int
    created_at: datetime


class ClientSummary(BaseModel):
    billed_paise: int
    credited_paise: int
    paid_cash_paise: int
    tds_settled_paise: int
    outstanding_paise: int
    unapplied_paise: int
