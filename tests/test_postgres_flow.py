"""Exercise the workspace API through PostgreSQL row policies in the disposable CI service."""

import os
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import pytest
import storage
from fastapi.testclient import TestClient
from routers import workspaces
from sqlalchemy import text
from workspace_helpers import join, org

from app import app


@pytest.mark.skipif(
    os.getenv("GITHUB_ACTIONS") != "true"
    or os.getenv("DATABASE_URL") != "postgresql+psycopg://queue:ci@localhost:5432/queue",
    reason="Requires the disposable Actions PostgreSQL service",
)
def test_restricted_payment_workflow(monkeypatch):
    ids = {name: str(uuid4()) for name in ("alice", "agent", "bob", "buyer")}
    monkeypatch.setattr(
        workspaces, "verified_identity", lambda name: (ids[name], name + "@example.test")
    )
    # Each request starts with an empty identity. Roll back the whole test before downgrade.
    with storage.engine().connect() as conn, TestClient(app) as client:
        conn.begin()
        conn.exec_driver_sql("SET LOCAL ROLE qs_runtime")

        @contextmanager
        def restricted():
            with conn.begin_nested():
                for setting in ("qs.org_id", "qs.user_id", "qs.email", "qs.invite", "qs.portal_id"):
                    conn.execute(text("SELECT set_config(:key,'',true)"), {"key": setting})

                def execute(sql, params=None):
                    result = conn.execute(text(sql), params or {})
                    return result.mappings() if result.returns_rows else result

                yield execute

        monkeypatch.setattr(workspaces, "session", restricted)

        def call(name, method, path, body=None, status=200):
            response = client.request(
                method, "/v1" + path, json=body, headers={"Authorization": f"Bearer {name}"}
            )
            assert response.status_code == status, response.text
            return response.json()

        root = org(call, "alice")
        other = org(call, "bob")
        join(call, root, "agent", "agent")
        content = (
            Path(__file__).resolve().parents[1] / "apps/web/public/sample-payments.csv"
        ).read_text()
        imports = root + "/imports"
        mapping = call("alice", "POST", imports + "/columns", {"content": content})["mapping"]
        body = {
            "content": content,
            "file_name": "sample.csv",
            "mapping": mapping,
            "new_customer": "Buyer",
        }
        preview = call("alice", "POST", imports + "/preview", body)
        result = call("alice", "POST", imports, {**body, "preview_id": preview["preview_id"]}, 201)
        cid = result["customer_id"]
        assert call("alice", "GET", imports)["items"][0]["added"] == 3
        assert call("alice", "GET", root + "/customers")[0]["customer_id"] == cid
        case = call(
            "alice", "POST", root + "/simulations", {"scenario": "duplicate", "amount": "100"}, 201
        )["cases"][0]
        sim = call(
            "alice", "POST", root + "/tickets/" + case["ticket_id"] + "/investigate", status=201
        )
        assert "duplicate_detected" in sim["reason_codes"]
        assert len(call("alice", "GET", root + "/transactions")["items"]) == 5
        assert len(call("alice", "GET", root + "/transactions?q=PAY-101")["items"]) == 1
        assert not call("bob", "GET", other + "/transactions")["items"]
        call("agent", "GET", imports, status=403)
        ticket = call(
            "alice",
            "POST",
            root + "/tickets",
            {"customer_id": cid, "complaint": "Failed PAY-101"},
            201,
        )
        path = root + "/tickets/" + ticket["ticket_id"]
        call("agent", "GET", path, status=404)
        call("alice", "POST", path + "/assign", {"user_id": ids["agent"]})
        match = call("agent", "POST", path + "/investigate", status=201)
        assert match["relevant_transaction_id"] == "TX-101" and match["human_review_required"]
        assert call("agent", "GET", path)["latest"] == match
        call("agent", "POST", path + "/comments", {"text": "Checked"}, 201)
        call("agent", "POST", path + "/submit", {"text": "Needs verification"})
        assert (
            call("alice", "POST", path + "/approve", {"text": "Reviewed evidence", "revision": 2})[
                "status"
            ]
            == "resolved"
        )
        aid = call(
            "alice",
            "POST",
            root + "/portal",
            {"email": "buyer@example.test", "customer_id": cid},
            201,
        )["access_id"]
        portal = "/portal/" + aid + "/tickets"
        assert call("buyer", "GET", "/portal")[0]["access_id"] == aid
        new = call(
            "buyer", "POST", portal, {"complaint": "Payment failed", "reference": "PAY-101"}, 201
        )["ticket_id"]
        case = portal + "/" + new
        path = root + "/tickets/" + new
        assert call("alice", "GET", path)["latest"]["relevant_transaction_id"] == "TX-101"
        call("alice", "POST", path + "/assign", {"user_id": ids["agent"]})
        call(
            "agent",
            "POST",
            path + "/transition",
            {"action": "request", "revision": 1, "text": "Receipt?"},
        )
        call("buyer", "POST", case + "/files", {"file_name": "receipt.txt", "content": "YWJj"}, 201)
        assert call("buyer", "GET", case)["messages"][0]["reason"] == "Receipt?"
        call(
            "buyer",
            "POST",
            case + "/respond",
            {"action": "reply", "revision": 2, "text": "Attached"},
        )
        call("agent", "POST", path + "/submit", {"text": "Done"})
        call("alice", "POST", path + "/approve", {"revision": 4, "text": "Checked"})
        call(
            "buyer",
            "POST",
            case + "/respond",
            {"action": "reopen", "revision": 5, "text": "More details"},
        )
        assert call("alice", "GET", path)["status"] == "reopened"
        call("bob", "GET", case, status=404)
        call("alice", "DELETE", root + "/portal/" + aid)
        call("buyer", "GET", case, status=404)
        folder = Path(__file__).resolve().parents[1] / "apps/web/public"
        files = {
            k: (folder / f"reconcile-{k}.csv").read_text()
            for k in ("orders", "payments", "settlements")
        }
        runs = root + "/reconciliations"
        rid = call("alice", "POST", runs, dict(title="Daily", **files), 202)["run_id"]
        run = runs + "/" + rid
        assert call("alice", "GET", run)["report"]["clean"] == 2
        call("agent", "GET", run, status=403)
        call("bob", "GET", other + "/reconciliations/" + rid, status=404)
        note = {"note": "Check invoice", "create_ticket": True}
        decision = call("alice", "POST", run + "/reviews/2", note, 201)
        assert decision["ticket_id"]
        assert call("alice", "GET", run)["report"]["rows"][1]["review"] == decision
        with restricted() as execute:
            execute("SELECT set_config('qs.user_id',:id,true)", {"id": ids["agent"]})
            execute("SELECT set_config('qs.org_id',:id,true)", {"id": root.split("/")[-1]})
            assert not execute("SELECT * FROM qs_reconciliations").all()
            assert not execute("SELECT * FROM qs_reconciliation_reviews").all()
        conn.rollback()
