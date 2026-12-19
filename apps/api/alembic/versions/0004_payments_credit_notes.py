"""Phase 4: payments, allocations, credit notes, idempotency keys, v_invoice_balances.

Revision ID: 0004
Revises: 0003
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

TENANT_TABLES = ("payments", "payment_allocations", "credit_notes", "idempotency_keys")


def upgrade() -> None:
    # Allocations carry client_id and reference both parents through it, so the database itself
    # rejects a payment applied to another client's invoice, whatever the application does.
    op.execute(
        "ALTER TABLE invoices ADD CONSTRAINT ux_invoices_client UNIQUE (org_id, id, client_id)"
    )
    op.execute("""
        CREATE TABLE payments (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            client_id uuid NOT NULL,
            received_on date NOT NULL,
            method text NOT NULL
                CHECK (method IN ('bank_transfer', 'upi', 'cheque', 'cash', 'other')),
            reference text,
            amount_paise bigint NOT NULL CHECK (amount_paise > 0),
            notes text,
            created_by uuid NOT NULL REFERENCES users(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (org_id, id),
            UNIQUE (org_id, id, client_id),
            FOREIGN KEY (org_id, client_id) REFERENCES clients (org_id, id)
        )
    """)
    op.execute("CREATE INDEX ix_payments_client_date ON payments (org_id, client_id, received_on)")
    op.execute("CREATE INDEX ix_payments_keyset ON payments (org_id, created_at DESC, id DESC)")
    op.execute("""
        CREATE TABLE payment_allocations (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            payment_id uuid NOT NULL,
            invoice_id uuid NOT NULL,
            client_id uuid NOT NULL,
            cash_paise bigint NOT NULL CHECK (cash_paise >= 0),
            tds_paise bigint NOT NULL DEFAULT 0 CHECK (tds_paise >= 0),
            created_by uuid NOT NULL REFERENCES users(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_allocation_positive CHECK (cash_paise + tds_paise > 0),
            UNIQUE (payment_id, invoice_id),
            UNIQUE (org_id, id),
            FOREIGN KEY (org_id, payment_id, client_id) REFERENCES payments (org_id, id, client_id),
            FOREIGN KEY (org_id, invoice_id, client_id) REFERENCES invoices (org_id, id, client_id)
        )
    """)
    op.execute("CREATE INDEX ix_allocations_invoice ON payment_allocations (org_id, invoice_id)")
    op.execute("CREATE INDEX ix_allocations_payment ON payment_allocations (org_id, payment_id)")

    op.execute("""
        CREATE TABLE credit_notes (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            invoice_id uuid NOT NULL,
            project_id uuid,
            number text NOT NULL,
            fy_label text NOT NULL,
            issue_date date NOT NULL,
            reason text NOT NULL CHECK (length(reason) BETWEEN 3 AND 500),
            gst_rate_bps integer NOT NULL CHECK (gst_rate_bps BETWEEN 0 AND 10000),
            taxable_paise bigint NOT NULL CHECK (taxable_paise > 0),
            cgst_paise bigint NOT NULL DEFAULT 0 CHECK (cgst_paise >= 0),
            sgst_paise bigint NOT NULL DEFAULT 0 CHECK (sgst_paise >= 0),
            igst_paise bigint NOT NULL DEFAULT 0 CHECK (igst_paise >= 0),
            total_paise bigint NOT NULL,
            pdf_key text,
            created_by uuid NOT NULL REFERENCES users(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_credit_note_total CHECK (
                total_paise = taxable_paise + cgst_paise + sgst_paise + igst_paise
            ),
            UNIQUE (org_id, number),
            UNIQUE (org_id, id),
            FOREIGN KEY (org_id, invoice_id) REFERENCES invoices (org_id, id),
            FOREIGN KEY (org_id, project_id) REFERENCES projects (org_id, id)
        )
    """)
    op.execute("CREATE INDEX ix_credit_notes_invoice ON credit_notes (org_id, invoice_id)")
    # Credit notes are legal documents: never edited or removed. Only the PDF key may be set.
    op.execute("""
        CREATE FUNCTION credit_notes_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION 'credit notes cannot be deleted' USING ERRCODE = 'check_violation';
            END IF;
            IF (to_jsonb(NEW) - 'pdf_key') IS DISTINCT FROM (to_jsonb(OLD) - 'pdf_key') THEN
                RAISE EXCEPTION 'credit notes cannot be edited' USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER credit_notes_guard BEFORE UPDATE OR DELETE ON credit_notes
        FOR EACH ROW EXECUTE FUNCTION credit_notes_guard()
    """)

    op.execute("""
        CREATE TABLE idempotency_keys (
            org_id uuid NOT NULL REFERENCES organizations(id),
            key text NOT NULL CHECK (length(key) BETWEEN 8 AND 200),
            request_hash text NOT NULL,
            status_code integer,
            response jsonb,
            created_at timestamptz NOT NULL DEFAULT now(),
            PRIMARY KEY (org_id, key)
        )
    """)

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (org_id = (SELECT app_current_org()))
            WITH CHECK (org_id = (SELECT app_current_org()))
        """)

    # security_invoker: the view runs with the caller's rights, so RLS on the base tables applies.
    op.execute("""
        CREATE VIEW v_invoice_balances WITH (security_invoker = true) AS
        SELECT
            i.org_id,
            i.id AS invoice_id,
            i.client_id,
            i.total_paise,
            COALESCE(cn.credited, 0)::bigint AS credited_paise,
            COALESCE(pa.cash, 0)::bigint AS paid_cash_paise,
            COALESCE(pa.tds, 0)::bigint AS tds_settled_paise,
            (i.total_paise - COALESCE(cn.credited, 0) - COALESCE(pa.cash, 0)
                - COALESCE(pa.tds, 0))::bigint AS outstanding_paise,
            CASE
                WHEN i.total_paise - COALESCE(cn.credited, 0) - COALESCE(pa.cash, 0)
                     - COALESCE(pa.tds, 0) <= 0 THEN 'paid'
                WHEN COALESCE(cn.credited, 0) + COALESCE(pa.cash, 0) + COALESCE(pa.tds, 0) > 0
                    THEN 'partial'
                ELSE 'unpaid'
            END AS payment_status,
            CASE
                WHEN i.total_paise - COALESCE(cn.credited, 0) - COALESCE(pa.cash, 0)
                     - COALESCE(pa.tds, 0) <= 0 THEN 0
                ELSE GREATEST(0, (now() AT TIME ZONE 'Asia/Kolkata')::date - i.due_date)
            END::integer AS days_overdue
        FROM invoices i
        LEFT JOIN (
            SELECT org_id, invoice_id, sum(total_paise) AS credited
            FROM credit_notes GROUP BY org_id, invoice_id
        ) cn ON cn.org_id = i.org_id AND cn.invoice_id = i.id
        LEFT JOIN (
            SELECT org_id, invoice_id, sum(cash_paise) AS cash, sum(tds_paise) AS tds
            FROM payment_allocations GROUP BY org_id, invoice_id
        ) pa ON pa.org_id = i.org_id AND pa.invoice_id = i.id
        WHERE i.status = 'issued'
    """)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS v_invoice_balances")
    for table in ("idempotency_keys", "credit_notes", "payment_allocations", "payments"):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    op.execute("DROP FUNCTION IF EXISTS credit_notes_guard()")
    op.execute("ALTER TABLE invoices DROP CONSTRAINT IF EXISTS ux_invoices_client")
