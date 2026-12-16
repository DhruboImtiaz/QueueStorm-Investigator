import os
import sqlite3
import tempfile
import unittest
from datetime import date
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from models.request_models import Transaction
from services.matcher import choose, rank_transactions

from app import app


class PhaseZero(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "test.db"
        self.enterContext(
            patch.dict(os.environ, DATABASE_URL=f"sqlite:///{path}", ENV="development")
        )
        command.upgrade(Config("alembic.ini"), "head")
        db = sqlite3.connect(path)
        self.addCleanup(db.close)

        for account in ("alice", "bob"):
            db.execute(
                "INSERT INTO qs_accounts VALUES (?, ?)",
                (account, sha256(account.encode()).hexdigest()),
            )
            db.execute(
                """INSERT INTO qs_transactions VALUES
                (?, ?, NULL, 'demo', 'REF-7', '2026-01-01T12:00:00Z',
                 'payment', 1234, 'Shop', 'failed')""",
                (account, account),
            )
        db.commit()
        self.db = db
        self.ticket = {"ticket_id": "T1", "complaint": "Payment failed 12.34 REF-7"}

    def call(self, path, payload=None, token=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        with TestClient(app) as client:
            response = client.request(
                "GET" if payload is None else "POST", path, json=payload, headers=headers
            )
        return response.status_code, response.json()

    def test_legacy(self):
        self.assertEqual(self.call("/health"), (200, {"status": "ok"}))
        self.assertEqual(self.call("/analyze-ticket", self.ticket)[0], 200)

    def test_isolation_and_history(self):
        for _ in range(2):
            status, result = self.call("/investigations", self.ticket, "alice")
            self.assertEqual(status, 201)
            self.assertEqual(result["relevant_transaction_id"], "alice")
            self.assertEqual(len(result["candidates"]), 1)
            self.assertEqual(result["confidence"] * 100, sum(result["confidence_points"].values()))
        self.assertEqual(self.call("/investigations/T1", None, "bob"), (200, []))
        history = self.call("/investigations/T1", None, "alice")[1]
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0], result)

    def test_reject_untrusted_inputs(self):
        for token in (None, "bad"):
            self.assertEqual(self.call("/investigations", self.ticket, token)[0], 401)
        for field in ("account_id", "transaction_history"):
            self.assertEqual(
                self.call("/investigations", {**self.ticket, field: "bob"}, "alice")[0], 422
            )

    def test_ambiguity(self):
        self.db.execute("""INSERT INTO qs_transactions VALUES
            ('alice','another',NULL,'demo','REF-8','bad','payment',1234,'Shop','failed')""")
        self.db.commit()
        self.ticket["complaint"] = "Payment failed 12.34"
        result = self.call("/investigations", self.ticket, "alice")[1]
        self.assertIsNone(result["relevant_transaction_id"])
        self.assertTrue(result["human_review_required"])
        self.assertIn("ambiguous_match", result["reason_codes"])
        self.assertEqual(len(result["candidates"]), 2)

    def test_precise_amount_and_date(self):
        txn = Transaction(
            transaction_id="TX-5",
            amount="12.34",
            timestamp="2026-01-01T01:00:00Z",
            type="transfer",
            status="success",
            counterparty="Shop",
        )
        ranked = rank_transactions("12.35 yesterday", [txn], date(2026, 1, 2))
        self.assertEqual(ranked[0].points, {"time": 20, "recent": 10})
        self.assertIsNone(choose(rank_transactions("12.35", [txn], date(2026, 1, 1)))[0])

    def test_weak_time_or_reference_suffix_cannot_select(self):
        txn = Transaction(
            transaction_id="TX-5",
            amount="7",
            timestamp="2026-01-01T01:00:00Z",
            type="transfer",
            status="success",
            counterparty="Shop",
        )
        for complaint in ("REF-7", "today", "01:07"):
            ranked = rank_transactions(complaint, [txn], date(2026, 1, 1))
            self.assertNotIn("amount", ranked[0].points)
            self.assertIsNone(choose(ranked)[0])

    def test_contradiction_lowers_score(self):
        self.db.execute("UPDATE qs_transactions SET status='success'")
        self.db.commit()
        result = self.call("/investigations", self.ticket, "alice")[1]
        self.assertEqual(result["confidence_points"]["contradiction"], -30)
        self.assertTrue(result["human_review_required"])

    def test_order_cannot_cross_accounts(self):
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("INSERT INTO qs_orders VALUES ('bob','ORD-1')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE qs_transactions SET order_id='ORD-1' WHERE account_id='alice'")

    def test_invalid_token_cannot_read_or_write(self):
        self.assertEqual(self.call("/investigations", self.ticket, "invalid")[0], 401)
        self.assertEqual(self.call("/investigations/T1", None, "invalid")[0], 401)
        self.assertEqual(self.call("/investigations/T1", None, "alice"), (200, []))

    def test_history_is_a_snapshot(self):
        status, original = self.call("/investigations", self.ticket, "alice")
        self.assertEqual(status, 201)
        self.db.execute("UPDATE qs_transactions SET status='success' WHERE account_id='alice'")
        self.db.commit()
        self.assertEqual(self.call("/investigations/T1", None, "alice"), (200, [original]))
        _, latest = self.call("/investigations", self.ticket, "alice")
        self.assertNotEqual(original["investigation_id"], latest["investigation_id"])
        self.assertNotEqual(original["evidence_verdict"], latest["evidence_verdict"])
        self.assertEqual(self.call("/investigations/T1", None, "alice"), (200, [latest, original]))
