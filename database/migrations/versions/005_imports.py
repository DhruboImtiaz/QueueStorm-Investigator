"""Store CSV batches separately from account and simulator records."""

from pathlib import Path

from alembic import op

revision = "005"
down_revision = "004"
root = Path(__file__).resolve().parents[1]


def upgrade():
    for statement in (root / "005.sql").read_text().split(";"):
        if statement.strip():
            op.execute(statement)
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql(
            (root / "005_postgres.sql").read_text(), execution_options={"no_parameters": True}
        )


def downgrade():
    if op.get_bind().exec_driver_sql("SELECT 1 FROM qs_payment_imports LIMIT 1").first():
        raise RuntimeError("Archive payment imports before downgrading")
    op.drop_table("qs_imported_payments")
    op.drop_table("qs_payment_imports")
