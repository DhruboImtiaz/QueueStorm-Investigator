from pathlib import Path

from alembic import op

revision = "001"
down_revision = None
tables = ("qs_accounts", "qs_orders", "qs_transactions", "qs_investigations")


def upgrade():
    sql = Path(__file__).resolve().parents[1].joinpath("001.sql").read_text()
    for statement in sql.split(";"):
        if statement.strip():
            op.execute(statement)
    if op.get_bind().dialect.name == "postgresql":
        for table in tables:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade():
    for table in reversed(tables):
        op.drop_table(table)
