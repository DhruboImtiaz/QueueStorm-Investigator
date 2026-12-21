"""Application checks for private case data, staged decisions and portal access."""

import base64
import sqlite3

import pytest
from workspace_helpers import join, org

RECEIPT = {"file_name": "sample.txt", "content": base64.b64encode(b"synthetic receipt").decode()}


def setup_case(call):
    a = org(call, "alice")
    join(call, a, "agent", "agent")
    cid = call(
        "alice", "POST", a + "/tickets", {"customer": "Buyer", "complaint": "I suspect fraud"}, 201
    )["ticket_id"]
    path = a + "/tickets/" + cid
    customer = call("alice", "GET", path)["customer_id"]
    grant = {"customer_id": customer, "email": "Buyer@example.test"}
    aid = call("alice", "POST", a + "/portal", grant, 201)["access_id"]
    return a, path, grant, "/portal/" + aid + "/tickets"


def step(call, root, action, rev, uid="alice", status=200):
    return call(
        uid,
        "POST",
        root + "/transition",
        {"text": "Reason for " + action, "action": action, "revision": rev},
        status,
    )


def test_assignment_and_stale_approval(api):
    call, _ = api
    a, path, _, _ = setup_case(call)
    t = call("alice", "GET", path)
    assert t["latest"]["human_review_required"] and t["priority"] == "critical"
    assert t["department"] == "fraud_risk" and t["due_at"] == t["created_at"] + 3600
    call("alice", "POST", path + "/assign", {"user_id": "agent"})
    step(call, path, "escalate", 1, "agent")
    call("agent", "POST", path + "/submit", {"text": "skip"}, 409)
    step(call, path, "resume", 2, "agent")
    call("agent", "POST", path + "/submit", {"text": "First proposal"})
    step(call, path, "return", 4, "agent", 403)
    step(call, path, "return", 4)
    call("agent", "POST", path + "/submit", {"text": "Revised"})
    call("alice", "POST", path + "/approve", status=422)
    call("alice", "POST", path + "/approve", {"text": "  ", "revision": 6}, 422)
    call("alice", "POST", path + "/approve", {"text": "Old", "revision": 4}, 409)
    call("alice", "POST", path + "/approve", {"text": "Checked", "revision": 6})
    t = call("alice", "GET", path)
    assert t["resolution"] == "Revised" and t["due_at"] is None
    assert [e["reason"] for e in t["events"][:4]] == [
        "Checked",
        "Revised",
        "Reason for return",
        "First proposal",
    ]
    assert t["events"][0]["actor"] == "alice" and t["events"][0]["previous_state"] == "review"
    for viewer in ("alice", "agent"):
        row = call(viewer, "GET", a + "/tickets")[0]
        assert row["resolution_times"] == [t["events"][0]["created_at"]]
        assert "events" not in row
    step(call, path, "close", 7)
    step(call, path, "reopen", 8, status=409)
    assert call("alice", "GET", path)["status"] == "closed"


def test_portal_lifecycle_and_visibility(api):
    call, _ = api
    a, staff, grant, portal = setup_case(call)
    assert call("buyer", "GET", "/portal")[0]["name"] == "alice shop"
    assert not call("buyer", "GET", portal)
    call("buyer", "GET", staff, status=404)
    call("agent", "POST", a + "/portal", grant, 403)
    call("buyer", "POST", portal, {"complaint": "x", "customer_id": "other"}, 422)
    body = {"complaint": "Payment failed", "reference": "PAY-101"}
    tid = call("buyer", "POST", portal, body, 201)["ticket_id"]
    customer = portal + "/" + tid
    path = a + "/tickets/" + tid
    call("buyer", "POST", customer + "/files", RECEIPT, 201)
    call("alice", "POST", path + "/files", {**RECEIPT, "file_name": "internal.txt"}, 201)
    call("alice", "POST", path + "/comments", {"text": "secret"}, 201)
    call("alice", "POST", path + "/assign", {"user_id": "agent"})
    assert len(call("alice", "GET", path)["previous"]) == 1
    assert not call("agent", "GET", path)["previous"]
    assert call("agent", "GET", path + "/files/1") == RECEIPT
    step(call, path, "request", 1, "agent")
    case = call("buyer", "GET", customer)
    assert case["messages"][0]["reason"] == "Reason for request"
    assert case["files"] == [{"slot": 1, "file_name": "sample.txt"}]
    assert not {"latest", "comments", "assignee", "payments", "events"}.intersection(case)
    call("other", "GET", customer, status=404)
    call("other", "POST", customer + "/files", RECEIPT, 404)
    reply = {"action": "reply", "text": "Here is the receipt", "revision": 2}
    call("buyer", "POST", customer + "/respond", reply)
    call("buyer", "POST", customer + "/respond", reply, 409)
    call("agent", "POST", path + "/submit", {"text": "Review completed"})
    assert call("buyer", "GET", customer)["resolution"] is None
    call("alice", "POST", path + "/approve", {"text": "Private decision", "revision": 4})
    resolved = call("buyer", "GET", customer)
    assert resolved["resolution"] == "Review completed" and "Private decision" not in str(resolved)
    call(
        "buyer",
        "POST",
        customer + "/respond",
        {"action": "reopen", "text": "Still waiting", "revision": 5},
    )
    reopened = call("alice", "GET", path)
    assert reopened["status"] == "reopened" and not reopened["resolution"] and reopened["due_at"]
    assert call("agent", "GET", a + "/tickets") == []
    assert "resolution_times" not in resolved
    rows = call("alice", "GET", a + "/tickets")
    assert len(next(r for r in rows if r["ticket_id"] == tid)["resolution_times"]) == 1
    call("agent", "GET", path, status=404)
    call("alice", "DELETE", a + portal.removesuffix("/tickets"))
    call("buyer", "GET", customer, status=404)
    new = call("alice", "POST", a + "/portal", grant, 201)
    assert not call("buyer", "GET", "/portal/" + new["access_id"] + "/tickets")


@pytest.mark.parametrize(
    "bad",
    [
        {"file_name": "../x.txt"},
        {"file_name": "a.exe"},
        {"file_name": "fake.pdf"},
        {"content": "!!"},
        {"content": base64.b64encode(b"x" * 524289).decode()},
    ],
)
def test_attachment_validation(api, bad):
    call, _ = api
    _, path, _, _ = setup_case(call)
    call("alice", "POST", path + "/files", {**RECEIPT, **bad}, 422)
    assert not call("alice", "GET", path)["files"]


def test_file_limits_and_assignment(api):
    call, _ = api
    _, path, _, _ = setup_case(call)
    for _ in range(5):
        call("alice", "POST", path + "/files", RECEIPT, 201)
    call("alice", "POST", path + "/files", RECEIPT, 409)
    call("agent", "GET", path + "/files/6", status=404)
    call("other", "GET", path + "/files/6", status=404)


def test_event_write_failure_rolls_back_transition(api):
    call, path = api
    _, url, _, _ = setup_case(call)
    with sqlite3.connect(path) as db:
        db.execute(
            "CREATE TRIGGER fail BEFORE INSERT ON qs_case_events BEGIN SELECT RAISE(ABORT,'test'); END"
        )
    call("alice", "POST", url + "/assign", {"user_id": "agent"}, 409)
    assert call("alice", "GET", url)["status"] == "open"
