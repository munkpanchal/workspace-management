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


class RevenueClientRow(BaseModel):
    client_id: uuid.UUID
    client_name: str
    by_month: list[int]  # aligned with RevenueReport.months
    total_paise: int


class RevenueReport(BaseModel):
    """Net taxable revenue: issued invoices by issue month, minus credit notes by their own
    issue month. GST is never revenue and void invoices are excluded."""

    months: list[date]  # first day of each month, oldest first
    clients: list[RevenueClientRow]
    totals_by_month: list[int]
    total_paise: int


class ProjectMargin(BaseModel):
    project_id: uuid.UUID
    code: str
    name: str
    status: str
    client_id: uuid.UUID
    client_name: str
    revenue_taxable_paise: int
    cost_paise: int
    margin_paise: int
    margin_pct: float | None  # null when revenue is zero


class MarginTotals(BaseModel):
    revenue_taxable_paise: int
    cost_paise: int
    margin_paise: int
    margin_pct: float | None


class MarginReport(BaseModel):
    totals: MarginTotals
    projects: list[ProjectMargin]


class RetainerMrrItem(BaseModel):
    retainer_id: uuid.UUID
    client_id: uuid.UUID
    client_name: str
    title: str
    monthly_amount_paise: int


class RetainerReport(BaseModel):
    """MRR is the monthly amount of active retainers only; paused and ended do not count."""

    mrr_paise: int
    active_count: int
    paused_count: int
    items: list[RetainerMrrItem]
