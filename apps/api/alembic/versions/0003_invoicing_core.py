"""Phase 3: doc_counters, invoices, invoice_lines and the immutability triggers.

Revision ID: 0003
Revises: 0002
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TENANT_TABLES = ("doc_counters", "invoices", "invoice_lines")


def upgrade() -> None:
    op.execute("""
        CREATE TABLE doc_counters (
            org_id uuid NOT NULL REFERENCES organizations(id),
            doc_type text NOT NULL CHECK (doc_type IN ('invoice', 'credit_note')),
            fy_label text NOT NULL CHECK (fy_label ~ '^[0-9]{4}-[0-9]{2}$'),
            last_number integer NOT NULL DEFAULT 0 CHECK (last_number >= 0),
            PRIMARY KEY (org_id, doc_type, fy_label)
        )
    """)
    op.execute("""
        CREATE TABLE invoices (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            client_id uuid NOT NULL,
            status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'issued', 'void')),
            number text,
            fy_label text,
            issue_date date,
            due_date date,
            place_of_supply_state_code text NOT NULL
                CHECK (place_of_supply_state_code ~ '^[0-9]{2}$'),
            tax_mode text CHECK (tax_mode IN ('intra', 'inter')),
            reverse_charge boolean NOT NULL DEFAULT false,
            subtotal_paise bigint NOT NULL DEFAULT 0 CHECK (subtotal_paise >= 0),
            cgst_paise bigint NOT NULL DEFAULT 0 CHECK (cgst_paise >= 0),
            sgst_paise bigint NOT NULL DEFAULT 0 CHECK (sgst_paise >= 0),
            igst_paise bigint NOT NULL DEFAULT 0 CHECK (igst_paise >= 0),
            total_paise bigint NOT NULL DEFAULT 0 CHECK (total_paise >= 0),
            org_snapshot jsonb,
            client_snapshot jsonb,
            pdf_key text,
            pdf_sha256 text,
            notes text,
            issued_at timestamptz,
            voided_at timestamptz,
            void_reason text,
            created_by uuid NOT NULL REFERENCES users(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (org_id, id),
            FOREIGN KEY (org_id, client_id) REFERENCES clients (org_id, id),
            CONSTRAINT ck_invoice_number CHECK (status = 'draft' OR number IS NOT NULL),
            CONSTRAINT ck_invoice_issued_fields CHECK (
                status = 'draft' OR (
                    fy_label IS NOT NULL AND issue_date IS NOT NULL AND due_date IS NOT NULL
                    AND tax_mode IS NOT NULL AND org_snapshot IS NOT NULL
                    AND client_snapshot IS NOT NULL AND issued_at IS NOT NULL
                )
            ),
            CONSTRAINT ck_invoice_void CHECK (
                (status = 'void') = (voided_at IS NOT NULL AND void_reason IS NOT NULL)
            ),
            CONSTRAINT ck_invoice_dates CHECK (
                issue_date IS NULL OR due_date IS NULL OR due_date >= issue_date
            ),
            CONSTRAINT ck_invoice_total CHECK (
                total_paise = subtotal_paise + cgst_paise + sgst_paise + igst_paise
            )
        )
    """)
    op.execute(
        "CREATE UNIQUE INDEX ux_invoices_number ON invoices (org_id, number) "
        "WHERE number IS NOT NULL"
    )
    op.execute("CREATE INDEX ix_invoices_status_due ON invoices (org_id, status, due_date)")
    op.execute("CREATE INDEX ix_invoices_client_date ON invoices (org_id, client_id, issue_date)")
    op.execute("CREATE INDEX ix_invoices_keyset ON invoices (org_id, created_at DESC, id DESC)")

    op.execute("""
        CREATE TABLE invoice_lines (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            org_id uuid NOT NULL REFERENCES organizations(id),
            invoice_id uuid NOT NULL,
            line_no integer NOT NULL CHECK (line_no > 0),
            project_id uuid,
            -- No foreign key yet: retainers arrive in Phase 5, which adds it.
            retainer_id uuid,
            period_start date,
            description text NOT NULL CHECK (length(description) BETWEEN 1 AND 500),
            sac_code text CHECK (sac_code ~ '^[0-9]{4,8}$'),
            quantity numeric(12, 3) NOT NULL CHECK (quantity > 0),
            unit_price_paise bigint NOT NULL CHECK (unit_price_paise >= 0),
            taxable_paise bigint NOT NULL CHECK (taxable_paise >= 0),
            gst_rate_bps integer NOT NULL CHECK (gst_rate_bps BETWEEN 0 AND 10000),
            cgst_paise bigint NOT NULL DEFAULT 0 CHECK (cgst_paise >= 0),
            sgst_paise bigint NOT NULL DEFAULT 0 CHECK (sgst_paise >= 0),
            igst_paise bigint NOT NULL DEFAULT 0 CHECK (igst_paise >= 0),
            UNIQUE (invoice_id, line_no),
            UNIQUE (org_id, id),
            FOREIGN KEY (org_id, invoice_id) REFERENCES invoices (org_id, id) ON DELETE CASCADE,
            FOREIGN KEY (org_id, project_id) REFERENCES projects (org_id, id)
        )
    """)
    op.execute("CREATE INDEX ix_invoice_lines_invoice ON invoice_lines (org_id, invoice_id)")
    op.execute(
        "CREATE INDEX ix_invoice_lines_project ON invoice_lines (org_id, project_id) "
        "WHERE project_id IS NOT NULL"
    )

    # Immutability lives in the database too, so a bug or a hand-written query cannot rewrite
    # an issued invoice. Only these columns may change after issue: the void transition and the
    # PDF location (the render task writes them after commit).
    op.execute("""
        CREATE FUNCTION invoices_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            mutable text[] := ARRAY['status', 'voided_at', 'void_reason', 'pdf_key', 'pdf_sha256',
                                    'updated_at'];
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF OLD.status <> 'draft' THEN
                    RAISE EXCEPTION 'invoice % is % and cannot be deleted', OLD.id, OLD.status
                        USING ERRCODE = 'check_violation';
                END IF;
                RETURN OLD;
            END IF;
            IF OLD.status = 'draft' THEN
                RETURN NEW;
            END IF;
            IF (to_jsonb(NEW) - mutable) IS DISTINCT FROM (to_jsonb(OLD) - mutable) THEN
                RAISE EXCEPTION 'invoice % is % and cannot be edited', OLD.id, OLD.status
                    USING ERRCODE = 'check_violation';
            END IF;
            IF NEW.status <> OLD.status AND NOT (OLD.status = 'issued' AND NEW.status = 'void')
            THEN
                RAISE EXCEPTION 'invoice % cannot go from % to %', OLD.id, OLD.status, NEW.status
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER invoices_guard BEFORE UPDATE OR DELETE ON invoices
        FOR EACH ROW EXECUTE FUNCTION invoices_guard()
    """)
    op.execute("""
        CREATE FUNCTION invoice_lines_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            parent_status text;
            rec record;
        BEGIN
            -- A line may be touched only while its invoice is a draft. An UPDATE is checked on
            -- both sides so a line cannot be moved out of, or into, a non-draft invoice.
            FOR rec IN
                SELECT org_id, invoice_id FROM (
                    SELECT OLD.org_id, OLD.invoice_id WHERE TG_OP IN ('UPDATE', 'DELETE')
                    UNION
                    SELECT NEW.org_id, NEW.invoice_id WHERE TG_OP IN ('INSERT', 'UPDATE')
                ) sides
            LOOP
                SELECT status INTO parent_status FROM invoices
                WHERE org_id = rec.org_id AND id = rec.invoice_id;
                -- No parent row: it is being deleted in this statement (a draft cascade).
                IF parent_status IS NOT NULL AND parent_status <> 'draft' THEN
                    RAISE EXCEPTION 'lines of a % invoice cannot be changed', parent_status
                        USING ERRCODE = 'check_violation';
                END IF;
            END LOOP;
            IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER invoice_lines_guard BEFORE INSERT OR UPDATE OR DELETE ON invoice_lines
        FOR EACH ROW EXECUTE FUNCTION invoice_lines_guard()
    """)

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_isolation ON {table}
            USING (org_id = (SELECT app_current_org()))
            WITH CHECK (org_id = (SELECT app_current_org()))
        """)


def downgrade() -> None:
    for table in ("invoice_lines", "invoices", "doc_counters"):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE")
    op.execute("DROP FUNCTION IF EXISTS invoice_lines_guard()")
    op.execute("DROP FUNCTION IF EXISTS invoices_guard()")
