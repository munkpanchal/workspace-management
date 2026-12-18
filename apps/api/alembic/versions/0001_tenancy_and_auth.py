"""Phase 1: users, refresh tokens, organizations, memberships, invitations, RLS.

Revision ID: 0001
Revises:
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TENANT_TABLES = ("invitations",)


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")

    # A transaction-local set_config leaves '' (not NULL) behind on a reused connection,
    # and ''::uuid raises. NULLIF turns it back into NULL so a missing setting means zero rows.
    op.execute("""
        CREATE FUNCTION app_current_org() RETURNS uuid
        LANGUAGE sql STABLE SET search_path = pg_catalog
        AS $$ SELECT NULLIF(current_setting('app.current_org', true), '')::uuid $$
    """)
    op.execute("""
        CREATE FUNCTION app_current_user() RETURNS uuid
        LANGUAGE sql STABLE SET search_path = pg_catalog
        AS $$ SELECT NULLIF(current_setting('app.current_user', true), '')::uuid $$
    """)

    # Global tables: no RLS. See docs/rls.md.
    op.execute("""
        CREATE TABLE users (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            email citext NOT NULL UNIQUE,
            password_hash text NOT NULL,
            full_name text NOT NULL,
            is_active boolean NOT NULL DEFAULT true,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE refresh_tokens (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            family_id uuid NOT NULL,
            token_hash text NOT NULL UNIQUE,
            expires_at timestamptz NOT NULL,
            revoked_at timestamptz,
            replaced_by uuid REFERENCES refresh_tokens(id),
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_refresh_tokens_family ON refresh_tokens (family_id)")
    op.execute("CREATE INDEX ix_refresh_tokens_user ON refresh_tokens (user_id)")

    op.execute("""
        CREATE TABLE organizations (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            name text NOT NULL,
            slug text NOT NULL UNIQUE,
            legal_name text,
            gstin text,
            pan text,
            state_code text CHECK (state_code ~ '^[0-9]{2}$'),
            address text,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE memberships (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            role text NOT NULL
                CHECK (role IN ('owner','admin','finance','project_manager','viewer')),
            status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','suspended')),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (org_id, user_id),
            UNIQUE (org_id, id)
        )
    """)
    op.execute("CREATE INDEX ix_memberships_user ON memberships (user_id)")
    op.execute("""
        CREATE TABLE invitations (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
            email citext NOT NULL,
            role text NOT NULL
                CHECK (role IN ('owner','admin','finance','project_manager','viewer')),
            token_hash text NOT NULL UNIQUE,
            expires_at timestamptz NOT NULL,
            accepted_at timestamptz,
            invited_by uuid NOT NULL REFERENCES users(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (org_id, id)
        )
    """)
    op.execute(
        "CREATE UNIQUE INDEX ux_invitations_pending ON invitations (org_id, email) "
        "WHERE accepted_at IS NULL"
    )

    # --- RLS -------------------------------------------------------------------------
    for table in ("organizations", "memberships", "invitations"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")

    # invitations: plain tenant policy.
    op.execute("""
        CREATE POLICY tenant_isolation ON invitations
        USING (org_id = (SELECT app_current_org()))
        WITH CHECK (org_id = (SELECT app_current_org()))
    """)

    # memberships: a user may READ their own rows in any org (org picker, /me, and the
    # tenant_context membership lookup). Every write needs the current org to match.
    op.execute("""
        CREATE POLICY membership_select ON memberships FOR SELECT
        USING (org_id = (SELECT app_current_org()) OR user_id = (SELECT app_current_user()))
    """)
    op.execute("""
        CREATE POLICY membership_insert ON memberships FOR INSERT
        WITH CHECK (org_id = (SELECT app_current_org()))
    """)
    op.execute("""
        CREATE POLICY membership_update ON memberships FOR UPDATE
        USING (org_id = (SELECT app_current_org()))
        WITH CHECK (org_id = (SELECT app_current_org()))
    """)
    op.execute("""
        CREATE POLICY membership_delete ON memberships FOR DELETE
        USING (org_id = (SELECT app_current_org()))
    """)

    # organizations: tenant key is id. READ if current org, or if the user is a member.
    # Sign-up generates the id first, sets it as the current org, then inserts.
    op.execute("""
        CREATE POLICY org_select ON organizations FOR SELECT
        USING (
            id = (SELECT app_current_org())
            OR EXISTS (
                SELECT 1 FROM memberships m
                WHERE m.org_id = organizations.id AND m.user_id = (SELECT app_current_user())
            )
        )
    """)
    op.execute("""
        CREATE POLICY org_insert ON organizations FOR INSERT
        WITH CHECK (id = (SELECT app_current_org()))
    """)
    op.execute("""
        CREATE POLICY org_update ON organizations FOR UPDATE
        USING (id = (SELECT app_current_org()))
        WITH CHECK (id = (SELECT app_current_org()))
    """)
    op.execute("""
        CREATE POLICY org_delete ON organizations FOR DELETE
        USING (id = (SELECT app_current_org()))
    """)


def downgrade() -> None:
    for table in ("invitations", "memberships", "organizations", "refresh_tokens", "users"):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    op.execute("DROP FUNCTION IF EXISTS app_current_user()")
    op.execute("DROP FUNCTION IF EXISTS app_current_org()")
