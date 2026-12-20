from typing import Annotated

from pydantic import BaseModel, Field

from app.schemas.common import OptStr, OptUpper, StrictModel


class SettingsOut(BaseModel):
    name: str
    legal_name: str | None
    gstin: str | None
    pan: str | None
    state_code: str | None
    address: str | None
    invoice_prefix: str | None
    default_payment_terms_days: int
    default_gst_rate_bps: int
    default_sac: str | None
    bank_details: str | None
    invoice_footer: str | None
    brand_color: str | None
    website: str | None
    contact_phone: str | None
    contact_email: str | None
    signatory_name: str | None
    # Short-lived signed URL for previewing the logo in settings. Not stored anywhere.
    logo_url: str | None


class SettingsUpdate(StrictModel):
    """PUT replaces every editable field, so omitted optional fields are cleared."""

    name: Annotated[str, Field(min_length=1, max_length=200)]
    legal_name: OptStr = Field(default=None, max_length=200)
    gstin: OptUpper = Field(default=None, max_length=15)
    pan: OptUpper = Field(default=None, max_length=10)
    state_code: OptStr = Field(default=None, max_length=2)
    address: OptStr = Field(default=None, max_length=1000)
    invoice_prefix: OptUpper = Field(default=None, pattern=r"^[A-Z0-9]{2,4}$")
    default_payment_terms_days: Annotated[int, Field(ge=0, le=365)] = 30
    default_gst_rate_bps: Annotated[int, Field(ge=0, le=10000)] = 1800
    default_sac: OptStr = Field(default=None, pattern=r"^[0-9]{4,8}$")
    bank_details: OptStr = Field(default=None, max_length=2000)
    invoice_footer: OptStr = Field(default=None, max_length=1000)
    brand_color: OptStr = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    website: OptStr = Field(default=None, max_length=120, pattern=r"^[A-Za-z0-9./:_~%-]+$")
    contact_phone: OptStr = Field(default=None, max_length=30, pattern=r"^[0-9+() -]{5,30}$")
    contact_email: OptStr = Field(
        default=None, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    signatory_name: OptStr = Field(default=None, max_length=120)
