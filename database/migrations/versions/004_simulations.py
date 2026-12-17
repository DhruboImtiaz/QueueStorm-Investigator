"""Isolate simulated payments and evaluation labels from verified account data."""

from pathlib import Path

from alembic import op

revision = "004"
down_revision = "003"
root = Path(__file__).resolve().parents[1]


def upgrade():
    for statement in (root / "004.sql").read_text().split(";"):
        if statement.strip():
            op.execute(statement)
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        conn.exec_driver_sql(
            (root / "004_postgres.sql").read_text(), execution_options={"no_parameters": True}
        )


def downgrade():
    if op.get_bind().exec_driver_sql("SELECT 1 FROM qs_simulated_payments LIMIT 1").first():
        raise RuntimeError("Archive simulation data before downgrading")
    op.drop_table("qs_simulation_labels")
    op.drop_table("qs_simulated_payments")
