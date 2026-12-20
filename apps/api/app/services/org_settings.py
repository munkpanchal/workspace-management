from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.api.deps import TenantContext
from app.core.errors import not_found
from app.core.storage import get_storage, org_key
from app.domain.tax_ids import check_tax_identity
from app.models.agency import OrgSettings
from app.models.tenancy import Organization
from app.schemas.settings import SettingsOut, SettingsUpdate
from app.services import audit
from app.services import logo as logo_image
from app.services.common import field_errors

_ORG_FIELDS = ("name", "legal_name", "gstin", "pan", "state_code", "address")
_SETTING_FIELDS = (
    "invoice_prefix",
    "default_payment_terms_days",
    "default_gst_rate_bps",
    "default_sac",
    "bank_details",
    "invoice_footer",
    "brand_color",
    "website",
    "contact_phone",
    "contact_email",
    "signatory_name",
)
_MASKED = ("bank_details",)
_LOGO_URL_TTL = 300


async def _load(ctx: TenantContext) -> tuple[Organization, OrgSettings]:
    # Settings are created lazily so organizations that predate this table still work.
    await ctx.session.execute(
        insert(OrgSettings)
        .values(org_id=ctx.org_id)
        .on_conflict_do_nothing(index_elements=["org_id"])
    )
    org = (
        await ctx.session.execute(select(Organization).where(Organization.id == ctx.org_id))
    ).scalar_one_or_none()
    settings = (
        await ctx.session.execute(
            select(OrgSettings).where(OrgSettings.org_id == ctx.org_id).with_for_update()
        )
    ).scalar_one_or_none()
    if org is None or settings is None:
        raise not_found()
    return org, settings


def _out(org: Organization, s: OrgSettings) -> SettingsOut:
    data: dict[str, Any] = {f: getattr(org, f) for f in _ORG_FIELDS}
    data |= {f: getattr(s, f) for f in _SETTING_FIELDS}
    data["logo_url"] = (
        get_storage().download_url(s.logo_key, "logo.png", _LOGO_URL_TTL) if s.logo_key else None
    )
    return SettingsOut(**data)


async def get_settings(ctx: TenantContext) -> SettingsOut:
    org, s = await _load(ctx)
    out = _out(org, s)
    await ctx.session.commit()  # persists the lazily created row
    return out


async def update_settings(ctx: TenantContext, body: SettingsUpdate) -> SettingsOut:
    org, s = await _load(ctx)
    new = body.model_dump()
    errors = check_tax_identity(new["gstin"], new["pan"], new["state_code"])
    if errors:
        raise field_errors(errors)
    if new["gstin"] and not new["state_code"]:
        new["state_code"] = new["gstin"][:2]
    before = _out(org, s).model_dump()
    before.pop("logo_url", None)
    for f in _ORG_FIELDS:
        setattr(org, f, new[f])
    for f in _SETTING_FIELDS:
        setattr(s, f, new[f])
    await ctx.session.flush()
    changes = audit.diff(before, new, (*_ORG_FIELDS, *_SETTING_FIELDS), masked=_MASKED)
    if changes:
        audit.record(
            ctx.session,
            org_id=ctx.org_id,
            actor_id=ctx.user_id,
            entity_type="org_settings",
            entity_id=ctx.org_id,
            action="update",
            changes=changes,
        )
    out = _out(org, s)
    await ctx.session.commit()
    return out


async def set_logo(ctx: TenantContext, raw: bytes) -> SettingsOut:
    """Validate, normalise and store a logo, then point the settings at it.

    The object key is content-addressed and never deleted, so an invoice that snapshotted an
    earlier logo still renders the same bytes after the logo changes.
    """
    png = logo_image.normalise(raw)
    name = f"logo-{logo_image.digest(png)}.png"
    key = org_key(ctx.org_id, "branding", name)
    get_storage().put(key, png, "image/png")
    return await _swap_logo(ctx, key)


async def clear_logo(ctx: TenantContext) -> SettingsOut:
    return await _swap_logo(ctx, None)


async def _swap_logo(ctx: TenantContext, key: str | None) -> SettingsOut:
    org, s = await _load(ctx)
    if s.logo_key != key:
        audit.record(
            ctx.session,
            org_id=ctx.org_id,
            actor_id=ctx.user_id,
            entity_type="org_settings",
            entity_id=ctx.org_id,
            action="update",
            changes={"logo_key": {"old": s.logo_key, "new": key}},
        )
        s.logo_key = key
        await ctx.session.flush()
    out = _out(org, s)
    await ctx.session.commit()
    return out
