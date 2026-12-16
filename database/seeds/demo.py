"""Create a local demo account and print its one-time generated access token."""

import os
import secrets
from hashlib import sha256

from storage import session, url


def seed():
    if os.getenv("ENV", "development") != "development" or not (
        url().startswith("sqlite:///") or os.getenv("ALLOW_DEMO_SEED") == "1"
    ):
        raise SystemExit(
            "Use development SQLite or opt in with ALLOW_DEMO_SEED=1 on a disposable development DB"
        )

    token = secrets.token_urlsafe(32)
    with session() as execute:
        execute(
            "INSERT INTO qs_accounts (account_id, token_hash) VALUES ('demo', :hash) ON CONFLICT(account_id) "
            "DO UPDATE SET token_hash = excluded.token_hash",
            {"hash": sha256(token.encode()).hexdigest()},
        )
        execute("INSERT INTO qs_orders VALUES ('demo', 'ORD-1') ON CONFLICT DO NOTHING")
        execute("""INSERT INTO qs_transactions VALUES
            ('demo','TX-1','ORD-1','sandbox','PAY-1','2026-06-26T12:00:00Z',
            'payment',25050,'Demo Shop','failed') ON CONFLICT DO NOTHING""")
    return token


if __name__ == "__main__":
    print(seed())
