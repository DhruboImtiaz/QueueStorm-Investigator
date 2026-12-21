"""Workspace reconciliation runs and immutable review decisions."""

from pathlib import Path

from alembic import op

revision = "007"
down_revision = "006"
root = Path(__file__).resolve().parents[1]


def upgrade():
    for statement in (root / "007.sql").read_text().split(";"):
        if statement.strip():
            op.execute(statement)
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql(
            (root / "007_postgres.sql").read_text(), execution_options={"no_parameters": True}
        )


def downgrade():
    conn = op.get_bind()
    if conn.exec_driver_sql("SELECT 1 FROM qs_reconciliations LIMIT 1").first():
        raise RuntimeError("Archive reconciliation data before downgrading")
    op.drop_table("qs_reconciliation_reviews")
    op.drop_table("qs_reconciliations")
