"""Exercise application authorization independently from PostgreSQL policies."""

import sqlite3

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from routers import workspaces

from app import app


@pytest.fixture
def api(tmp_path, monkeypatch):
    path = tmp_path / "workspaces.db"
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(
        workspaces,
        "verified_identity",
        lambda uid: (uid, None if uid == "unconfirmed" else f"{uid}@example.test"),
    )
    with TestClient(app) as client:

        def call(uid, method, path, body=None, status=200):
            response = client.request(
                method,
                "/v1" + path,
                json=body,
                headers={"Authorization": f"Bearer {uid}"} if uid else {},
            )
            assert response.status_code == status, response.text
            return response.json()

        yield call, path


def org(call, owner):
    o = call(owner, "POST", "/organizations", {"name": owner + " shop"}, 201)
    return "/organizations/" + o["org_id"]


def invite(call, workspace, email="agent", role="agent"):
    return call(
        "alice",
        "POST",
        workspace + "/invitations",
        {"email": email + "@example.test", "role": role},
        201,
    )


def join(call, workspace, uid, role):
    token = invite(call, workspace, uid, role)["token"]
    return call(uid, "POST", "/invitations/accept", {"token": token})


def test_registration_and_isolation(api):
    call, _ = api
    call(None, "GET", "/me", status=401)
    call("unconfirmed", "GET", "/me", status=403)
    a, b = org(call, "alice"), org(call, "bob")
    assert call("alice", "GET", "/me")["organizations"] == [
        {"role": "owner", "name": "alice shop", "org_id": a.split("/")[-1]}
    ]
    call("alice", "PATCH", a, {"name": "First"})
    call("alice", "PUT", "/me", {"name": "Alice"})
    assert call("alice", "GET", a + "/team")["members"][0]["display_name"] == "Alice"
    for other, workspace in [("bob", a), ("alice", b)]:
        for path in ("/team", "/tickets"):
            call(other, "GET", workspace + path, status=404)
        call(other, "PATCH", workspace, {"name": "bad"}, 404)
        call(
            other,
            "POST",
            workspace + "/invitations",
            {"email": "guest@example.test", "role": "manager"},
            404,
        )


def test_invites_are_single_use_email_bound_and_revocable(api):
    call, path = api
    a = org(call, "alice")
    result = invite(call, a)
    body = {"token": result["token"]}
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT token_hash FROM qs_invitations").fetchone()[0] != body["token"]
    call("other", "POST", "/invitations/accept", body, 404)
    call("agent", "POST", "/invitations/accept", {**body, "role": "owner"}, 422)
    assert call("agent", "POST", "/invitations/accept", body)["role"] == "agent"
    call("agent", "POST", "/invitations/accept", body, 404)
    revoked = invite(call, a, "friend")
    item = call("alice", "GET", a + "/team")["invitations"][0]
    call("alice", "DELETE", a + "/invitations/" + item["invite_id"])
    call("friend", "POST", "/invitations/accept", {"token": revoked["token"]}, 404)
    expired = invite(call, a, "friend")
    with sqlite3.connect(path) as db:
        db.execute("UPDATE qs_invitations SET expires_at=1")
    call("friend", "POST", "/invitations/accept", {"token": expired["token"]}, 404)


def test_role_changes_and_revocation(api):
    call, _ = api
    a = org(call, "alice")
    join(call, a, "member", "manager")
    call("member", "PATCH", a, {"name": "no"}, 403)
    call("member", "POST", a + "/invitations", {"email": "new@example.test", "role": "agent"}, 403)
    call("alice", "PATCH", a + "/members/member", {"role": "agent"})
    call("member", "POST", a + "/tickets", {"customer": "Bob", "complaint": "Failed"}, 403)
    call("alice", "DELETE", a + "/members/alice", status=404)
    call("alice", "DELETE", a + "/members/member")
    call("member", "GET", a + "/team", status=404)


def test_assigned_ticket_lifecycle(api):
    call, path = api
    a = org(call, "alice")
    org(call, "bob")
    join(call, a, "manager", "manager")
    join(call, a, "agent", "agent")
    root = a + "/tickets"
    body = {"customer": "QA", "complaint": "My payment of 250.50 failed PAY-1"}
    tid = call("manager", "POST", root, body, 201)["ticket_id"]
    url = root + "/" + tid
    assert call("agent", "GET", root) == []
    call("agent", "GET", url, status=404)
    call("manager", "POST", url + "/assign", {"user_id": "bob"}, 404)
    call("manager", "POST", url + "/assign", {"user_id": "agent"})
    call("bob", "GET", url, status=404)
    call("bob", "POST", url + "/investigate", status=404)
    call("agent", "POST", url + "/assign", {"user_id": "agent"}, 403)
    call("agent", "POST", url + "/comments", {"text": "Checked payment"}, 201)
    blank = call("agent", "POST", url + "/investigate", status=201)
    assert blank["relevant_transaction_id"] is None and blank["human_review_required"]
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO qs_accounts VALUES ('buyer','digest')")
        db.execute("UPDATE qs_customers SET account_id='buyer'")
        db.execute("""INSERT INTO qs_transactions VALUES ('buyer','TX-1',NULL,'demo','PAY-1',
         '2026-01-01T12:00:00Z','payment',25050,'Shop','failed')""")
    result = call("agent", "POST", url + "/investigate", status=201)
    assert result["relevant_transaction_id"] == "TX-1"
    detail = call("manager", "GET", url)
    assert detail["latest"] == result and detail["comments"][0]["body"] == "Checked payment"
    call("agent", "POST", url + "/submit", {"text": "Escalate to payments"})
    call("agent", "POST", url + "/approve", status=403)
    assert call("manager", "POST", url + "/approve")["status"] == "resolved"
    call("manager", "POST", url + "/approve", status=409)


def test_customer_scope_and_removing_assignee(api):
    call, _ = api
    a, b = org(call, "alice"), org(call, "bob")
    join(call, a, "agent", "agent")
    case = call("alice", "POST", a + "/tickets", {"customer": "Test", "complaint": "One"}, 201)
    cid = call("alice", "GET", a + "/customers")[0]["customer_id"]
    body = {"customer_id": cid, "complaint": "Two"}
    call("bob", "POST", b + "/tickets", body, 404)
    call("alice", "POST", a + "/tickets", body, 201)
    assert len(call("alice", "GET", a + "/customers")) == 1
    path = a + "/tickets/" + case["ticket_id"]
    call("alice", "POST", path + "/assign", {"user_id": "agent"})
    call("alice", "DELETE", a + "/members/agent")
    call("agent", "GET", path, status=404)
    assert call("alice", "GET", path)["assignee"] == "alice"


def test_notes_remain_after_member_removal(api):
    call, _ = api
    a = org(call, "alice")
    join(call, a, "agent", "agent")
    case = call("alice", "POST", a + "/tickets", {"customer": "QA", "complaint": "Refund"}, 201)
    path = a + "/tickets/" + case["ticket_id"]
    call("alice", "POST", path + "/assign", {"user_id": "agent"})
    call("agent", "POST", path + "/comments", {"text": "Needs review"}, 201)
    call("alice", "DELETE", a + "/members/agent")
    call("agent", "GET", path, status=404)
    note = call("alice", "GET", path)["comments"][0]
    assert note["display_name"] == "Former member" and note["body"] == "Needs review"


def test_used_invite_cannot_restore_removed_access(api):
    call, _ = api
    red, blue = org(call, "alice"), org(call, "bob")
    claim = {"token": invite(call, red, "bob")["token"]}
    call("bob", "POST", "/invitations/accept", claim)
    call("alice", "PATCH", red + "/members/bob", {"role": "manager"})
    call("alice", "DELETE", red + "/members/bob")
    call("bob", "POST", "/invitations/accept", claim, 404)
    call("bob", "GET", red + "/tickets", status=404)
    assert call("bob", "GET", "/me")["organizations"] == [
        {"org_id": blue.split("/")[-1], "role": "owner", "name": "bob shop"}
    ]
    assert join(call, red, "bob", "agent")["role"] == "agent"


@pytest.mark.parametrize(
    "scenario",
    [
        "normal",
        "failed",
        "duplicate",
        "outage",
        "delayed_refund",
        "missing_confirmation",
        "settlement_delay",
        "suspicious_activity",
    ],
)
def test_simulated_cases_have_independent_ground_truth(api, scenario):
    call, path = api
    a = org(call, "alice")
    join(call, a, "manager", "manager")
    body = {"scenario": scenario, "amount": "235.40", "count": 2}
    cases = call("manager", "POST", a + "/simulations", body, 201)["cases"]
    assert len(cases) == 2
    case = cases[0]
    tid = case["ticket_id"]
    history = call("alice", "GET", a + "/transactions?customer_id=" + case["customer_id"])["items"]
    assert len(history) == {"duplicate": 2, "outage": 3}.get(scenario, 1)
    assert all(p["amount"] == "235.40" and p["source"] == "simulator" for p in history)
    assert all("scenario" not in p and "expected_transaction_id" not in p for p in history)
    if scenario == "duplicate":
        assert len({p["payment_reference"] for p in history}) == 2
        assert len({p["order_id"] for p in history}) == 1
    if scenario == "delayed_refund":
        assert history[0]["refund_status"] == "pending"
    with sqlite3.connect(path) as db:
        target, label = db.execute(
            "SELECT expected_transaction_id,scenario FROM qs_simulation_labels WHERE ticket_id=?",
            (tid,),
        ).fetchone()
        assert label == scenario and target == history[0]["transaction_id"]
        assert db.execute("SELECT count(*) FROM qs_transactions").fetchone() == (0,)
        db.execute("DELETE FROM qs_simulation_labels WHERE ticket_id=?", (tid,))
    result = call("alice", "POST", a + "/tickets/" + tid + "/investigate", status=201)
    assert result["relevant_transaction_id"] == target
    assert "scenario" not in result
    assert {c["transaction_id"] for c in result["candidates"]} <= {
        p["transaction_id"] for p in history
    }


def test_payment_access_and_assignment(api):
    call, _ = api
    a, b = org(call, "alice"), org(call, "bob")
    join(call, a, "agent", "agent")
    body = {"scenario": "failed", "amount": "0.01"}
    for who, code in [(None, 401), ("bob", 404), ("agent", 403)]:
        call(who, "POST", a + "/simulations", body, code)
        call(who, "GET", a + "/transactions", status=code)
    case = call("alice", "POST", a + "/simulations", body, 201)["cases"][0]
    assert not call("bob", "GET", b + "/transactions")["items"]
    ticket_path = a + "/tickets/" + case["ticket_id"]
    call("agent", "POST", ticket_path + "/investigate", status=404)
    call("alice", "POST", ticket_path + "/assign", {"user_id": "agent"})
    result = call("agent", "POST", ticket_path + "/investigate", status=201)
    assert result["relevant_transaction_id"]
    call("agent", "GET", a + "/transactions", status=403)
    call("alice", "DELETE", a + "/members/agent")
    call("agent", "POST", ticket_path + "/investigate", status=404)


def test_transaction_validation_and_pagination(api):
    call, _ = api
    a = org(call, "alice")
    body = {"scenario": "duplicate", "amount": "199.99", "count": 13}
    for bad in [
        {"scenario": "unknown"},
        {"amount": 0},
        {"amount": "0.001"},
        {"count": 21},
        {"customer_id": "external"},
        {"account_id": "external"},
        {"count": True},
    ]:
        call("alice", "POST", a + "/simulations", {**body, **bad}, 422)
    assert not call("alice", "GET", a + "/transactions")["items"]
    call("alice", "POST", a + "/simulations", body, 201)
    first = call("alice", "GET", a + "/transactions?q=demopay")
    last = call("alice", "GET", a + "/transactions?offset=25")
    assert first["has_more"] and len(first["items"]) == 25
    assert not last["has_more"] and len(last["items"]) == 1
    assert len({p["transaction_id"] for p in first["items"] + last["items"]}) == 26
    ref = last["items"][0]["payment_reference"]
    assert call("alice", "GET", a + "/transactions?q=" + ref) == last
    assert not call("alice", "GET", a + "/transactions?q=%25")["items"]


def test_verified_accounts_take_precedence(api):
    call, path = api
    a = org(call, "alice")
    case = call(
        "alice", "POST", a + "/simulations", {"scenario": "failed", "amount": "99.99"}, 201
    )["cases"][0]
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO qs_accounts VALUES ('verified','fake')")
        db.execute("""INSERT INTO qs_transactions VALUES
            ('verified','real-tx',NULL,'test','REF','2026-06-01','payment',9999,'QA','failed')""")
        db.execute(
            "UPDATE qs_customers SET account_id='verified' WHERE customer_id=?",
            (case["customer_id"],),
        )
    items = call("alice", "GET", a + "/transactions")["items"]
    assert len(items) == 1 and items[0]["source"] == "account" and items[0]["currency"] is None
    result = call("alice", "POST", a + "/tickets/" + case["ticket_id"] + "/investigate", status=201)
    assert result["relevant_transaction_id"] == "real-tx"
