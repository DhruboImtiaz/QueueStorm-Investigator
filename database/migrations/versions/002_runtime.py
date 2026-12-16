"""Restrict PostgreSQL runtime access to the current Supabase user."""

from pathlib import Path

from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    if op.get_bind().dialect.name == "postgresql":
        sql = Path(__file__).resolve().parents[1].joinpath("002.sql").read_text()
        op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def downgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    if (
        op.get_bind()
        .exec_driver_sql("SELECT 1 FROM qs_accounts WHERE auth_user_id IS NOT NULL LIMIT 1")
        .first()
    ):
        raise RuntimeError("Migrate linked accounts before downgrading")
    for table, policy in [
        ("qs_investigations", "qs_append_history"),
        ("qs_investigations", "qs_read_history"),
        ("qs_transactions", "qs_read_transactions"),
        ("qs_accounts", "qs_identity"),
    ]:
        op.execute(f"DROP POLICY {policy} ON public.{table}")
    op.execute("REVOKE SELECT (account_id, auth_user_id) ON public.qs_accounts FROM qs_runtime")
    op.execute("REVOKE SELECT ON public.qs_transactions FROM qs_runtime")
    op.execute("REVOKE SELECT, INSERT ON public.qs_investigations FROM qs_runtime")
    op.execute("REVOKE USAGE ON SCHEMA public FROM qs_runtime")
    op.execute("DROP ROLE qs_runtime")
    op.execute("DROP INDEX public.qs_order_lookup")
    op.execute("ALTER TABLE public.qs_accounts DROP CONSTRAINT qs_one_identity")
    op.execute("ALTER TABLE public.qs_accounts DROP COLUMN auth_user_id")
    op.execute("ALTER TABLE public.qs_accounts ALTER COLUMN token_hash SET NOT NULL")
