"""Phase 5: retainers, billing periods, and the scheduler's org index.

Revision ID: 0005
Revises: 0004
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE retainers (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            client_id uuid NOT NULL,
            project_id uuid,
            title text NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
            monthly_amount_paise bigint NOT NULL CHECK (monthly_amount_paise > 0),
            gst_rate_bps integer NOT NULL CHECK (gst_rate_bps BETWEEN 0 AND 10000),
            sac_code text CHECK (sac_code ~ '^[0-9]{4,8}$'),
            billing_day integer NOT NULL CHECK (billing_day BETWEEN 1 AND 28),
            start_date date NOT NULL,
            end_date date,
            status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'ended')),
            auto_issue boolean NOT NULL DEFAULT false,
            -- Set while paused; on resume, months whose billing date fell in between are skipped.
            paused_on date,
            created_by uuid NOT NULL REFERENCES users(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_retainer_dates CHECK (end_date IS NULL OR end_date >= start_date),
            UNIQUE (org_id, id),
            FOREIGN KEY (org_id, client_id) REFERENCES clients (org_id, id),
            FOREIGN KEY (org_id, project_id) REFERENCES projects (org_id, id)
        )
    """)
    op.execute("CREATE INDEX ix_retainers_status ON retainers (org_id, status)")
    op.execute("CREATE INDEX ix_retainers_client ON retainers (org_id, client_id)")

    # One row per billed (or deliberately skipped) month. The unique key is the idempotency guard:
    # whoever inserts the row creates the invoice. invoice_id is null for a skipped month, and is
    # set to null if the draft is deleted, so deleting a draft means "skip this month".
    op.execute("""
        CREATE TABLE retainer_periods (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            retainer_id uuid NOT NULL,
            period_start date NOT NULL CHECK (extract(day FROM period_start) = 1),
            invoice_id uuid,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (retainer_id, period_start),
            FOREIGN KEY (org_id, retainer_id) REFERENCES retainers (org_id, id),
            -- Deferred: the row is inserted before the invoice it points at, in one transaction.
            FOREIGN KEY (invoice_id) REFERENCES invoices (id)
                ON DELETE SET NULL (invoice_id) DEFERRABLE INITIALLY DEFERRED
        )
    """)
    op.execute("CREATE INDEX ix_retainer_periods_invoice ON retainer_periods (org_id, invoice_id)")
    op.execute("""
        ALTER TABLE invoice_lines ADD CONSTRAINT fk_invoice_lines_retainer
        FOREIGN KEY (org_id, retainer_id) REFERENCES retainers (org_id, id)
    """)
    for table in ("retainers", "retainer_periods"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (org_id = (SELECT app_current_org()))
            WITH CHECK (org_id = (SELECT app_current_org()))
        """)

    # The daily task has no tenant yet, so it cannot read RLS-protected tables to find work.
    # This table lists only organization ids, is filled by a trigger, and is read-only for the
    # runtime role: an id by itself exposes nothing, and the task then runs under that tenant.
    op.execute("""
        CREATE TABLE retainer_orgs (
            org_id uuid PRIMARY KEY REFERENCES organizations(id) ON DELETE CASCADE
        )
    """)
    op.execute("REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON retainer_orgs FROM app_runtime")
    op.execute("ALTER TABLE retainer_orgs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE retainer_orgs FORCE ROW LEVEL SECURITY")
    # Deliberately readable across tenants (it holds only ids). Only the migrator role, which
    # owns the trigger function, may write.
    op.execute("CREATE POLICY scheduler_read ON retainer_orgs FOR SELECT USING (true)")
    op.execute("""
        CREATE POLICY owner_write ON retainer_orgs FOR INSERT TO app_migrator WITH CHECK (true)
    """)
    op.execute("""
        CREATE FUNCTION note_retainer_org() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
        BEGIN
            INSERT INTO retainer_orgs (org_id) VALUES (NEW.org_id) ON CONFLICT DO NOTHING;
            RETURN NEW;
        END $$
    """)
    op.execute("REVOKE ALL ON FUNCTION note_retainer_org() FROM PUBLIC")
    op.execute("""
        CREATE TRIGGER retainers_note_org AFTER INSERT ON retainers
        FOR EACH ROW EXECUTE FUNCTION note_retainer_org()
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS retainer_orgs")
    op.execute("DROP FUNCTION IF EXISTS note_retainer_org()")
    op.execute("ALTER TABLE invoice_lines DROP CONSTRAINT IF EXISTS fk_invoice_lines_retainer")
    op.execute("DROP TABLE IF EXISTS retainer_periods")
    op.execute("DROP TABLE IF EXISTS retainers CASCADE")
