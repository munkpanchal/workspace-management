"""Phase 6: v_project_financials, and an index for month-bucketed revenue.

Revision ID: 0006
Revises: 0005
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Revenue is taxable value only (GST is never revenue). Void invoices are excluded by the
    # status filter. A credit note always belongs to an issued invoice (void is refused once a
    # credit note exists), and it reduces a project's revenue only when it is tagged to that
    # project; untagged credit notes reduce client revenue but no project's margin.
    # security_invoker: runs with the caller's rights, so RLS on the base tables applies.
    op.execute("""
        CREATE VIEW v_project_financials WITH (security_invoker = true) AS
        SELECT
            p.org_id,
            p.id AS project_id,
            p.client_id,
            (COALESCE(rev.taxable, 0) - COALESCE(cn.taxable, 0))::bigint AS revenue_taxable_paise,
            COALESCE(c.cost, 0)::bigint AS cost_paise,
            (COALESCE(rev.taxable, 0) - COALESCE(cn.taxable, 0) - COALESCE(c.cost, 0))::bigint
                AS margin_paise,
            CASE
                WHEN COALESCE(rev.taxable, 0) - COALESCE(cn.taxable, 0) = 0 THEN NULL
                ELSE round(
                    (COALESCE(rev.taxable, 0) - COALESCE(cn.taxable, 0) - COALESCE(c.cost, 0))
                    * 100.0 / (COALESCE(rev.taxable, 0) - COALESCE(cn.taxable, 0)),
                    2
                )
            END AS margin_pct
        FROM projects p
        LEFT JOIN (
            SELECT l.org_id, l.project_id, sum(l.taxable_paise) AS taxable
            FROM invoice_lines l
            JOIN invoices i ON i.org_id = l.org_id AND i.id = l.invoice_id
            WHERE i.status = 'issued' AND l.project_id IS NOT NULL
            GROUP BY l.org_id, l.project_id
        ) rev ON rev.org_id = p.org_id AND rev.project_id = p.id
        LEFT JOIN (
            SELECT n.org_id, n.project_id, sum(n.taxable_paise) AS taxable
            FROM credit_notes n
            WHERE n.project_id IS NOT NULL
            GROUP BY n.org_id, n.project_id
        ) cn ON cn.org_id = p.org_id AND cn.project_id = p.id
        LEFT JOIN (
            SELECT org_id, project_id, sum(amount_paise) AS cost
            FROM project_costs GROUP BY org_id, project_id
        ) c ON c.org_id = p.org_id AND c.project_id = p.id
    """)
    op.execute(
        "CREATE INDEX ix_invoices_issue_date ON invoices (org_id, issue_date) "
        "WHERE status = 'issued'"
    )
    op.execute("CREATE INDEX ix_credit_notes_issue_date ON credit_notes (org_id, issue_date)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_credit_notes_issue_date")
    op.execute("DROP INDEX IF EXISTS ix_invoices_issue_date")
    op.execute("DROP VIEW IF EXISTS v_project_financials")
