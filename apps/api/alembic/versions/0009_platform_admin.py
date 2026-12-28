"""Platform superadmin and organization suspension.

Revision ID: 0009
Revises: 0008
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The boolean primary key allows one row, so there is at most one superadmin. Only the
    # migrator can write it: no API bug or compromised runtime role can grant the role.
    op.execute("""
        CREATE TABLE platform_admin (
            singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
            user_id uuid NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON platform_admin FROM app_runtime")
    op.execute("""
        CREATE FUNCTION app_is_superadmin() RETURNS boolean
        LANGUAGE sql STABLE SET search_path = public
        AS $$ SELECT EXISTS (SELECT 1 FROM platform_admin WHERE user_id = app_current_user()) $$
    """)

    # A row means suspended. Separate from organizations so a tenant's own UPDATE cannot lift it.
    op.execute("""
        CREATE TABLE org_suspensions (
            org_id uuid PRIMARY KEY REFERENCES organizations(id) ON DELETE CASCADE,
            suspended_by uuid NOT NULL REFERENCES users(id),
            suspended_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON org_suspensions FROM app_runtime")
    op.execute("ALTER TABLE org_suspensions ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE org_suspensions FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY member_read ON org_suspensions FOR SELECT
        USING (
            org_id = (SELECT app_current_org())
            OR EXISTS (
                SELECT 1 FROM memberships m
                WHERE m.org_id = org_suspensions.org_id AND m.user_id = (SELECT app_current_user())
            )
        )
    """)

    # Cross-tenant access exists only for the owner role, only when the current user is the
    # superadmin, and app_runtime reaches it only through the two functions below.
    op.execute("""
        CREATE POLICY platform_read ON organizations FOR SELECT TO app_migrator
        USING ((SELECT app_is_superadmin()))
    """)
    op.execute("""
        CREATE POLICY platform_read ON memberships FOR SELECT TO app_migrator
        USING ((SELECT app_is_superadmin()))
    """)
    op.execute("""
        CREATE POLICY platform_write ON org_suspensions TO app_migrator
        USING ((SELECT app_is_superadmin())) WITH CHECK ((SELECT app_is_superadmin()))
    """)

    op.execute(r"""
        CREATE FUNCTION platform_list_orgs(p_search text, p_limit integer, p_offset integer)
        RETURNS TABLE (
            id uuid, name text, created_at timestamptz, member_count bigint,
            owner_emails text[], suspended_at timestamptz, total bigint
        )
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
            SELECT o.id, o.name, o.created_at,
                   (SELECT count(*) FROM memberships m WHERE m.org_id = o.id),
                   ARRAY(SELECT u.email::text FROM memberships m JOIN users u ON u.id = m.user_id
                         WHERE m.org_id = o.id AND m.role = 'owner' ORDER BY u.email),
                   s.suspended_at,
                   count(*) OVER ()
            FROM organizations o
            LEFT JOIN org_suspensions s ON s.org_id = o.id
            WHERE app_is_superadmin()
              AND (p_search IS NULL OR strpos(lower(o.name), lower(p_search)) > 0)
            ORDER BY o.created_at DESC, o.id
            LIMIT p_limit OFFSET p_offset
        $$
    """)
    # Returns false when the organization does not exist. Repeating a call changes nothing.
    op.execute("""
        CREATE FUNCTION platform_set_org_suspended(
            p_org uuid, p_suspended boolean, p_request_id text
        ) RETURNS boolean
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
        DECLARE
            changed integer;
            previous_org text := coalesce(current_setting('app.current_org', true), '');
        BEGIN
            IF NOT app_is_superadmin() THEN
                RAISE insufficient_privilege;
            END IF;
            IF NOT EXISTS (SELECT 1 FROM organizations WHERE id = p_org) THEN
                RETURN false;
            END IF;
            IF p_suspended THEN
                INSERT INTO org_suspensions (org_id, suspended_by)
                VALUES (p_org, app_current_user()) ON CONFLICT DO NOTHING;
            ELSE
                DELETE FROM org_suspensions WHERE org_id = p_org;
            END IF;
            GET DIAGNOSTICS changed = ROW_COUNT;
            IF changed > 0 THEN
                -- The organization sees this in its own audit log.
                PERFORM set_config('app.current_org', p_org::text, true);
                INSERT INTO audit_log
                    (org_id, actor_user_id, entity_type, entity_id, action, changes, request_id)
                VALUES (p_org, app_current_user(), 'organization', p_org, 'update',
                        jsonb_build_object('suspended',
                            jsonb_build_object('old', NOT p_suspended, 'new', p_suspended)),
                        p_request_id);
                PERFORM set_config('app.current_org', previous_org, true);
            END IF;
            RETURN true;
        END $$
    """)
    for fn in (
        "platform_list_orgs(text, integer, integer)",
        "platform_set_org_suspended(uuid, boolean, text)",
    ):
        op.execute(f"REVOKE ALL ON FUNCTION {fn} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {fn} TO app_runtime")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS platform_set_org_suspended(uuid, boolean, text)")
    op.execute("DROP FUNCTION IF EXISTS platform_list_orgs(text, integer, integer)")
    op.execute("DROP POLICY IF EXISTS platform_read ON memberships")
    op.execute("DROP POLICY IF EXISTS platform_read ON organizations")
    op.execute("DROP TABLE IF EXISTS org_suspensions")
    op.execute("DROP FUNCTION IF EXISTS app_is_superadmin()")
    op.execute("DROP TABLE IF EXISTS platform_admin")
