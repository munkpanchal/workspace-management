import uuid
from datetime import date

from pydantic import BaseModel

from app.domain.receivables import Bucket


class AgingInvoice(BaseModel):
    invoice_id: uuid.UUID
    number: str
    due_date: date
    outstanding_paise: int
    days_overdue: int
    bucket: Bucket


class AgingBuckets(BaseModel):
    current: int = 0
    d1_30: int = 0
    d31_60: int = 0
    d61_90: int = 0
    d90_plus: int = 0
    total: int = 0


class AgingClient(AgingBuckets):
    client_id: uuid.UUID
    client_name: str
    invoices: list[AgingInvoice]


class AgingReport(BaseModel):
    as_of: date
    totals: AgingBuckets
    clients: list[AgingClient]
