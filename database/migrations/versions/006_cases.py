"""Ticket workflow, private evidence and scoped customer portal access."""

from pathlib import Path

from alembic import op

revision = "006"
down_revision = "005"
root = Path(__file__).resolve().parents[1]


def upgrade():
    for statement in (root / "006.sql").read_text().split(";"):
        if statement.strip():
            op.execute(statement)
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql(
            (root / "006_postgres.sql").read_text(), execution_options={"no_parameters": True}
        )


def downgrade():
    conn = op.get_bind()
    for table in ("qs_case_events", "qs_case_files", "qs_portal_access"):
        if conn.exec_driver_sql(f"SELECT 1 FROM {table} LIMIT 1").first():
            raise RuntimeError("Archive ticket workflow data before downgrading")
    if conn.dialect.name == "postgresql":
        for table, policy in [
            ("qs_organizations", "portal_name"),
            ("qs_comments", "staff_comments"),
            ("qs_ticket_investigations", "staff_analysis"),
            ("qs_evidence", "staff_reasons"),
            *[
                ("qs_tickets", name)
                for name in ("portal_ticket", "portal_create", "portal_reply", "agent_stage")
            ],
        ]:
            op.execute(f"DROP POLICY {policy} ON {table}")
    op.drop_index("qs_portal_tickets", table_name="qs_tickets")
    op.drop_index("qs_recent_results", table_name="qs_ticket_investigations")
    for col in ("reopened_at", "revision", "stage", "portal_id", "requester"):
        op.drop_column("qs_tickets", col)
    for table in ("qs_case_files", "qs_case_events", "qs_portal_access"):
        op.drop_table(table)
