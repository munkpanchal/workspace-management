"""Invoice branding: brand colour, logo, and the contact lines printed on the invoice.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

# logo_key already exists (migration 0002).
_COLUMNS = ("brand_color", "website", "contact_phone", "contact_email", "signatory_name")


def upgrade() -> None:
    # Nullable and additive, so the previous release keeps working against this schema.
    for name in _COLUMNS:
        op.add_column("org_settings", sa.Column(name, sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_org_settings_brand_color", "org_settings", "brand_color ~ '^#[0-9A-Fa-f]{6}$'"
    )


def downgrade() -> None:
    op.drop_constraint("ck_org_settings_brand_color", "org_settings", type_="check")
    for name in reversed(_COLUMNS):
        op.drop_column("org_settings", name)
