"""Phase 7: purge expired idempotency keys without a tenant.

Revision ID: 0007
Revises: 0006
"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The maintenance task has no tenant, and a policy for "any tenant may delete expired rows"
    # would also let any tenant read other organizations' stored responses. Instead the right is
    # given to the owner role only, and the task reaches it through a SECURITY DEFINER function
    # that can do exactly one thing: delete keys older than the retention window.
    op.execute("""
        CREATE POLICY purge_expired_read ON idempotency_keys FOR SELECT TO app_migrator
        USING (created_at < now() - interval '7 days')
    """)
    op.execute("""
        CREATE POLICY purge_expired ON idempotency_keys FOR DELETE TO app_migrator
        USING (created_at < now() - interval '7 days')
    """)
    op.execute("""
        CREATE FUNCTION purge_idempotency_keys() RETURNS bigint
        LANGUAGE sql SECURITY DEFINER SET search_path = public AS $$
            WITH gone AS (
                DELETE FROM idempotency_keys
                WHERE created_at < now() - interval '7 days' RETURNING 1
            )
            SELECT count(*) FROM gone
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION purge_idempotency_keys() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION purge_idempotency_keys() TO app_runtime")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS purge_idempotency_keys()")
    op.execute("DROP POLICY IF EXISTS purge_expired ON idempotency_keys")
    op.execute("DROP POLICY IF EXISTS purge_expired_read ON idempotency_keys")
