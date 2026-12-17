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
    ids = {name: str(uuid4()) for name in ("alice", "agent", "bob")}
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
                for setting in ("qs.org_id", "qs.user_id", "qs.email", "qs.invite"):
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
        assert call("alice", "POST", path + "/approve")["status"] == "resolved"
        conn.rollback()
