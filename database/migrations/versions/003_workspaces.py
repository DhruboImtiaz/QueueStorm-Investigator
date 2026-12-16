"""Organization workspaces. Preserve all original account records."""

from pathlib import Path

from alembic import op

revision = "003"
down_revision = "002"
root = Path(__file__).resolve().parents[1]
tables = (
    "profiles",
    "organizations",
    "memberships",
    "invitations",
    "customers",
    "tickets",
    "ticket_investigations",
    "evidence",
    "comments",
    "incidents",
    "incident_tickets",
)


def upgrade():
    for statement in (root / "003.sql").read_text().split(";"):
        if statement.strip():
            op.execute(statement)
    if op.get_bind().dialect.name == "postgresql":
        op.get_bind().exec_driver_sql(
            (root / "003_postgres.sql").read_text(), execution_options={"no_parameters": True}
        )


def downgrade():
    conn = op.get_bind()
    if conn.exec_driver_sql("SELECT 1 FROM qs_profiles LIMIT 1").first():
        raise RuntimeError("Archive and migrate workspace data before downgrading")
    pg = conn.dialect.name == "postgresql"
    if pg:
        op.execute("DROP POLICY workspace_source ON public.qs_transactions")
        # Remove policies first because they refer to other tables.
        for table, policy in conn.exec_driver_sql(
            "SELECT tablename,policyname FROM pg_policies WHERE schemaname='public'"
        ).all():
            if table in {"qs_" + t for t in tables}:
                op.execute(
                    f'DROP POLICY "{policy.replace(chr(34), chr(34) * 2)}" ON public.{table}'
                )
        op.execute("DROP FUNCTION qs_private.member_role(text)")
        op.execute("DROP FUNCTION qs_private.uid()")
        op.execute("DROP SCHEMA qs_private")
    for name in reversed(tables):
        op.drop_table("qs_" + name)
