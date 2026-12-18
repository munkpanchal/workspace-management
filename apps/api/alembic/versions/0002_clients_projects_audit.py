"""Phase 2: org_settings, clients, contacts, projects, project_costs, audit_log.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TENANT_TABLES = ("org_settings", "clients", "contacts", "projects", "project_costs", "audit_log")

GSTIN_RE = "^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$"
PAN_RE = "^[A-Z]{5}[0-9]{4}[A-Z]$"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE org_settings (
            org_id uuid PRIMARY KEY REFERENCES organizations(id) ON DELETE CASCADE,
            invoice_prefix text CHECK (invoice_prefix ~ '^[A-Z0-9]{2,4}$'),
            default_payment_terms_days integer NOT NULL DEFAULT 30
                CHECK (default_payment_terms_days BETWEEN 0 AND 365),
            default_gst_rate_bps integer NOT NULL DEFAULT 1800
                CHECK (default_gst_rate_bps BETWEEN 0 AND 10000),
            default_sac text CHECK (default_sac ~ '^[0-9]{4,8}$'),
            bank_details text,
            invoice_footer text,
            logo_key text,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute(f"""
        CREATE TABLE clients (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            name text NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
            legal_name text,
            gstin text CHECK (gstin ~ '{GSTIN_RE}'),
            pan text CHECK (pan ~ '{PAN_RE}'),
            state_code text CHECK (state_code ~ '^[0-9]{{2}}$'),
            billing_address text,
            email text,
            status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','archived')),
            payment_terms_days integer CHECK (payment_terms_days BETWEEN 0 AND 365),
            default_tds_section text,
            default_tds_rate_bps integer CHECK (default_tds_rate_bps BETWEEN 0 AND 10000),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (org_id, id),
            CHECK (gstin IS NULL OR left(gstin, 2) = state_code)
        )
    """)
    op.execute("CREATE UNIQUE INDEX ux_clients_name ON clients (org_id, lower(name))")
    op.execute("CREATE INDEX ix_clients_status ON clients (org_id, status, created_at, id)")

    op.execute("""
        CREATE TABLE contacts (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            client_id uuid NOT NULL,
            name text NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
            email text,
            phone text,
            is_primary boolean NOT NULL DEFAULT false,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (org_id, id),
            FOREIGN KEY (org_id, client_id) REFERENCES clients (org_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ix_contacts_client ON contacts (org_id, client_id)")
    op.execute(
        "CREATE UNIQUE INDEX ux_contacts_primary ON contacts (org_id, client_id) WHERE is_primary"
    )

    op.execute("""
        CREATE TABLE projects (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            client_id uuid NOT NULL,
            code text NOT NULL CHECK (code ~ '^[A-Z0-9][A-Z0-9._-]{1,19}$'),
            name text NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
            billing_type text NOT NULL CHECK (billing_type IN ('fixed','retainer')),
            status text NOT NULL DEFAULT 'active'
                CHECK (status IN ('active','on_hold','completed','cancelled')),
            budget_paise bigint NOT NULL DEFAULT 0 CHECK (budget_paise >= 0),
            start_date date,
            end_date date,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (org_id, id),
            UNIQUE (org_id, code),
            CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date),
            FOREIGN KEY (org_id, client_id) REFERENCES clients (org_id, id)
        )
    """)
    op.execute("CREATE INDEX ix_projects_client ON projects (org_id, client_id)")
    op.execute("CREATE INDEX ix_projects_status ON projects (org_id, status, created_at, id)")

    op.execute("""
        CREATE TABLE project_costs (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            project_id uuid NOT NULL,
            vendor_name text NOT NULL CHECK (length(vendor_name) BETWEEN 1 AND 200),
            category text NOT NULL CHECK (category IN ('freelancer','vendor','tool','other')),
            description text,
            amount_paise bigint NOT NULL CHECK (amount_paise > 0),
            incurred_on date NOT NULL,
            created_by uuid NOT NULL REFERENCES users(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (org_id, id),
            FOREIGN KEY (org_id, project_id) REFERENCES projects (org_id, id)
        )
    """)
    op.execute("CREATE INDEX ix_project_costs_project ON project_costs (org_id, project_id)")

    op.execute("""
        CREATE TABLE audit_log (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            org_id uuid NOT NULL REFERENCES organizations(id),
            actor_user_id uuid REFERENCES users(id),
            entity_type text NOT NULL,
            entity_id uuid NOT NULL,
            action text NOT NULL CHECK (action IN ('create','update','delete')),
            changes jsonb NOT NULL DEFAULT '{}'::jsonb,
            request_id text,
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX ix_audit_entity ON audit_log (org_id, entity_type, entity_id, created_at)"
    )
    op.execute("CREATE INDEX ix_audit_recent ON audit_log (org_id, created_at DESC, id DESC)")
    # Append-only: the runtime role may insert and read, never change or remove history.
    op.execute("REVOKE UPDATE, DELETE, TRUNCATE ON audit_log FROM app_runtime")

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (org_id = (SELECT app_current_org()))
            WITH CHECK (org_id = (SELECT app_current_org()))
        """)


def downgrade() -> None:
    for table in reversed(TENANT_TABLES):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
