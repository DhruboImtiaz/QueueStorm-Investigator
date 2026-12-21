import os
import sqlite3
import time
from pathlib import Path

import pytest
from celery.contrib.testing.worker import start_worker
from reconciliation_worker import celery, compare
from services.reconciliation import parse, reconcile
from workspace_helpers import join, org


def sample():
    root = Path(__file__).resolve().parents[1] / "apps/web/public"
    files = ("orders", "payments", "settlements")
    data = {k: (root / f"reconcile-{k}.csv").read_text() for k in files}
    return {"title": "Daily checks", **data}


def datasets():
    return {k: parse(k, v) for k, v in sample().items() if k != "title"}


def test_comparison():
    report = reconcile(**datasets())
    rows = report["rows"]
    assert rows[0]["method"] == "Reference" and rows[1]["method"] == "Order ID"
    assert rows[4]["method"] == "Customer, amount & time"
    assert rows[1]["issues"] == rows[2]["issues"] == ["Amount mismatch", "Possible duplicate"]
    assert rows[3]["issues"] == ["Missing order confirmation", "Missing settlement"]
    assert rows[5]["issues"] == ["Partial payment", "Settlement mismatch"]
    assert rows[6]["issues"] == ["Unexpected refund"]
    assert rows[7]["candidates"] == ["ORD-107", "ORD-108"]
    assert rows[7]["issues"] == ["Ambiguous match", "Settlement pending"]
    assert rows[8]["issues"] == rows[9]["issues"] == ["Order awaiting match review"]
    assert report["total"] == "6300.50" and report["matched"] == "2450.00"
    assert report["unmatched"] == "3850.50" and report["outstanding"] == "950.50"
    assert report["clean"] == 2 and report["excess"] == "850.00"
    assert report["gateways"]["demopay"] == dict(count=4, issues=3)


def test_matching_collisions_and_window():
    data = datasets()
    p = data["payments"][0]
    p["order_id"] = "ORD-102"
    rows = reconcile(**data)["rows"]
    assert rows[0]["issues"] == ["Ambiguous match"]
    p = data["payments"][4]
    dup = {**p, "transaction_id": "other"}
    result = reconcile(data["orders"], [dup, p])
    assert all("Ambiguous match" in r["issues"] for r in result["rows"][:2])
    assert result["outstanding"] is None
    p["occurred_at"] = "2026-12-02T04:12:01+00:00"
    assert reconcile(data["orders"], [p])["rows"][0]["issues"] == ["Unmatched payment"]
    p["occurred_at"] = "2026-12-02T04:12:00+00:00"
    assert not reconcile(data["orders"], [p])["rows"][0]["issues"]


def test_status_and_settlement():
    data = datasets()
    p = data["payments"][0]
    p.update(status="failed")
    report = reconcile(data["orders"], [p], data["settlements"])
    assert report["rows"][0]["issues"] == ["Status mismatch", "Unexpected settlement"]
    assert report["total"] == "0.00" and report["rows"][-1]["issues"] == ["Unmatched settlement"]
    p.update(status="success", settlement_status="pending")
    assert reconcile(data["orders"], [p])["outstanding"] == "1250.00"


@pytest.mark.parametrize(
    "before,after",
    [
        ("TX-402", "TX-401"),
        ("1250.00", "1.234"),
        ("1250.00", "NaN"),
        ("09:05:00+06:00", "09:05:00"),
        ("success", "???"),
        ("gateway", "status"),
    ],
)
def test_invalid_payments(before, after):
    with pytest.raises(ValueError):
        parse("payments", sample()["payments"].replace(before, after))


def test_refund_and_orphan_records():
    data = datasets()
    order = data["orders"][0]
    payment = data["payments"][0]
    order.update(status="refunded")
    payment.update(refund_status="completed")
    assert not reconcile([order], [payment])["rows"][0]["issues"]
    payment.update(refund_status="none")
    assert reconcile([order], [payment])["rows"][0]["issues"] == ["Status mismatch"]
    order.update(status="paid")
    payment.update(customer_id="other", payment_reference="unrelated")
    rows = reconcile([order], [payment])["rows"]
    assert rows[0]["issues"] == ["Unmatched payment"]
    assert rows[1]["issues"] == ["Paid order without payment"]


def test_workflow(api):
    call, db = api
    root = org(call, "alice")
    join(call, root, "manager", "manager")
    join(call, root, "agent", "agent")
    other = org(call, "bob")
    path = root + "/reconciliations"
    call("agent", "POST", path, sample(), 403)
    call("alice", "POST", path, {**sample(), "orders": "bad"}, 422)
    assert not call("alice", "GET", path)
    rid = call("manager", "POST", path, sample(), 202)["run_id"]
    run = path + "/" + rid
    assert call("alice", "GET", path)[0]["status"] == "complete"
    call("agent", "GET", run, status=403)
    call("bob", "GET", other + "/reconciliations/" + rid, status=404)
    compare(root.split("/")[-1], rid, "manager")
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT inputs FROM qs_reconciliations").fetchone() == (None,)
    reviews = run + "/reviews/"
    note = {"note": "Checked the gateway."}
    call("manager", "POST", reviews + "1", note, 422)
    call("agent", "POST", reviews + "2", note, 403)
    call("alice", "POST", reviews + "2", note, 201)
    body = {**note, "create_ticket": True}
    call("alice", "POST", reviews + "3", {**body, "customer_id": "bad"}, 422)
    tid = call("manager", "POST", reviews + "3", body, 201)["ticket_id"]
    call("alice", "POST", reviews + "3", body, 409)
    assert len(call("alice", "GET", root + "/customers")) == 1
    assert len(call("alice", "GET", root + "/tickets")) == 1
    ticket = call("alice", "GET", root + "/tickets/" + tid)
    assert "TX-403" in ticket["complaint"] and ticket["latest"]
    rows = call("manager", "GET", run)["report"]["rows"]
    assert rows[1]["review"]["note"] == note["note"] and rows[2]["review"]["ticket_id"] == tid


@pytest.mark.skipif(not os.getenv("QS_TEST_REDIS_URL"), reason="Requires disposable Redis")
def test_background_comparison(api, monkeypatch):
    call, _ = api
    broker = os.environ["QS_TEST_REDIS_URL"]
    monkeypatch.setenv("REDIS_URL", broker)
    monkeypatch.setenv("CELERY_BROKER_URL", broker)
    path = org(call, "alice") + "/reconciliations"
    rid = call("alice", "POST", path, sample(), 202)["run_id"]
    assert call("alice", "GET", path + "/" + rid)["status"] == "queued"
    with start_worker(celery, perform_ping_check=False, pool="solo"):
        for _ in range(60):
            run = call("alice", "GET", path + "/" + rid)
            if run["status"] == "complete":
                break
            time.sleep(0.1)
        assert run["report"]["clean"] == 2
