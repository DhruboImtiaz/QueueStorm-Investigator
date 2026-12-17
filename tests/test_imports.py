"""Payment imports are previewed, scoped by organization and committed atomically."""

import sqlite3
from pathlib import Path

import pytest
from workspace_helpers import join, org

SAMPLE = (Path(__file__).resolve().parents[1] / "apps/web/public/sample-payments.csv").read_text()
HEADER, FIRST, SECOND, THIRD = SAMPLE.splitlines()


def payload(call, root, content=SAMPLE, uid="alice", customer=None):
    columns = call(uid, "POST", root + "/imports/columns", {"content": content})
    return {
        "content": content,
        "file_name": "payments.csv",
        "mapping": columns["mapping"],
        **({"customer_id": customer} if customer else {"new_customer": "Rina"}),
    }


def review(call, root, body, uid="alice"):
    preview = call(uid, "POST", root + "/imports/preview", body)
    return preview, {**body, "preview_id": preview["preview_id"]}


def test_import_to_ticket_and_verified_precedence(api):
    call, path = api
    a = org(call, "alice")
    join(call, a, "manager", "manager")
    join(call, a, "agent", "agent")
    body = payload(call, a, uid="manager")
    preview, commit = review(call, a, body, "manager")
    assert preview["added"] == 3 and not preview["errors"]
    assert preview["sample"][1]["counterparty"] == "Paper, Ink and Co"
    assert preview["sample"][0]["occurred_at"] == "2026-11-30T03:10:00+00:00"
    assert not call("alice", "GET", a + "/customers")
    assert not call("alice", "GET", a + "/imports")["items"]
    call("alice", "POST", a + "/imports", commit, 409)
    result = call("manager", "POST", a + "/imports", commit, 201)
    cid = result["customer_id"]
    assert call("alice", "GET", a + "/customers")[0]["can_import"] is True
    batch = call("alice", "GET", a + "/imports")["items"][0]
    assert batch["added"] == 3 and batch["customer_id"] == cid and batch["imported_by"] == "manager"
    assert "content" not in batch
    transactions = call("alice", "GET", a + "/transactions?q=PAY-101")["items"]
    assert len(transactions) == 1 and transactions[0]["source"] == "csv"
    assert transactions[0]["amount"] == "250.50"
    tid = call(
        "alice",
        "POST",
        a + "/tickets",
        {"customer_id": cid, "complaint": "Payment failed, 250.50 PAY-101"},
        201,
    )["ticket_id"]
    ticket = a + "/tickets/" + tid
    call("agent", "POST", ticket + "/investigate", status=404)
    call("alice", "POST", ticket + "/assign", {"user_id": "agent"})
    match = call("agent", "POST", ticket + "/investigate", status=201)
    assert match["relevant_transaction_id"] == "TX-101" and match["human_review_required"]
    assert "unverified_csv_history" in match["reason_codes"]
    assert "Unverified CSV" in match["agent_summary"] and "failed" in match["agent_summary"]
    assert "confirmed" not in match["customer_reply"]
    assert call("agent", "GET", ticket)["latest"] == match
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT count(*) FROM qs_transactions").fetchone() == (0,)
        db.execute("INSERT INTO qs_accounts VALUES ('real','token')")
        db.execute("UPDATE qs_customers SET account_id='real' WHERE customer_id=?", (cid,))
    assert not call("alice", "GET", a + "/transactions")["items"]
    assert (
        call("agent", "POST", ticket + "/investigate", status=201)["relevant_transaction_id"]
        is None
    )
    call("alice", "POST", a + "/imports/preview", payload(call, a, customer=cid), 422)


def test_replay_changed_file_and_conflicts(api):
    call, _ = api
    a = org(call, "alice")
    content = "\n".join([HEADER, FIRST, FIRST])
    preview, commit = review(call, a, payload(call, a, content))
    assert preview["duplicate_lines"] == [3] and preview["added"] == 1
    call("alice", "POST", a + "/imports", {**commit, "content": SAMPLE}, 409)
    cid = call("alice", "POST", a + "/imports", commit, 201)["customer_id"]
    call("alice", "POST", a + "/imports", commit, 409)
    same = payload(call, a, content, customer=cid)
    preview, commit = review(call, a, same)
    assert preview["skipped"] == 2 and preview["added"] == 0
    call("alice", "POST", a + "/imports", commit, 422)
    for changed in [
        FIRST.replace("250.50", "20"),
        FIRST.replace("TX-101", "TX-999"),
        FIRST.replace("PAY-101", "PAY-999"),
    ]:
        bad = {**same, "content": "\n".join([HEADER, SECOND, changed])}
        preview, commit = review(call, a, bad)
        assert preview["errors"][0]["line"] == 3
        call("alice", "POST", a + "/imports", commit, 422)
    assert len(call("alice", "GET", a + "/transactions")["items"]) == 1
    preview, commit = review(call, a, payload(call, a, customer=cid))
    assert (preview["added"], preview["skipped"]) == (2, 1)
    call("alice", "POST", a + "/imports", commit, 201)
    assert len(call("alice", "GET", a + "/imports")["items"]) == 2
    assert len(call("alice", "GET", a + "/transactions")["items"]) == 3


def test_mapping_invalid_rows_and_boundaries(api):
    call, _ = api
    a = org(call, "alice")
    custom = "\ufeff" + SAMPLE.replace("transaction_id", "Payment code")
    body = payload(call, a, custom)
    call("alice", "POST", a + "/imports/preview", body, 422)
    body["mapping"]["transaction_id"] = "Payment code"
    assert review(call, a, body)[0]["added"] == 3
    body["mapping"]["transaction_id"] = "gateway"
    call("alice", "POST", a + "/imports/preview", body, 422)
    data = "\n".join(
        [
            HEADER,
            FIRST,
            SECOND.replace("790.00", "0.001"),
            SECOND.replace("BDT", "USD"),
            SECOND.replace("+06:00", ""),
            THIRD.replace(",pending,", ",weird,"),
            "broken,row",
        ]
    )
    preview, commit = review(call, a, payload(call, a, data))
    assert [e["line"] for e in preview["errors"]] == [3, 4, 5, 6, 7]
    call("alice", "POST", a + "/imports", commit, 422)
    assert not call("alice", "GET", a + "/customers")
    assert not call("alice", "GET", a + "/imports")["items"]


@pytest.mark.parametrize(
    "data",
    [
        "a,A\n1,2",
        'a\n"bad',
        "",
        HEADER,
        HEADER + "\n" + (FIRST + "\n") * 1001,
        "a\n\x00",
        "a\n" + "ঢ" * 360000,
    ],
)
def test_bad_files(api, data):
    call, _ = api
    a = org(call, "alice")
    call("alice", "POST", a + "/imports/columns", {"content": data}, 422)


def test_import_permissions_and_customer_boundaries(api):
    call, _ = api
    a, b = org(call, "alice"), org(call, "bob")
    join(call, a, "agent", "agent")
    preview, commit = review(call, a, payload(call, a))
    for uid, code in [(None, 401), ("agent", 403), ("bob", 404)]:
        call(uid, "GET", a + "/imports", status=code)
        call(uid, "POST", a + "/imports/columns", {"content": SAMPLE}, code)
        call(uid, "POST", a + "/imports/preview", payload(call, a), code)
        call(uid, "POST", a + "/imports", commit, code)
    cid = call("alice", "POST", a + "/imports", commit, 201)["customer_id"]
    assert not call("bob", "GET", b + "/imports")["items"]
    call("bob", "POST", b + "/imports/preview", payload(call, b, uid="bob", customer=cid), 422)
    assert review(call, b, payload(call, b, uid="bob"), "bob")[0]["added"] == 3
    sim = call("alice", "POST", a + "/simulations", {"amount": "12", "scenario": "failed"}, 201)[
        "cases"
    ][0]
    call(
        "alice", "POST", a + "/imports/preview", payload(call, a, customer=sim["customer_id"]), 422
    )
    assert len(review(call, a, payload(call, a))[0]["errors"]) == 3
    data = "customer_id," + HEADER + "\nwrong," + FIRST
    assert (
        "customer_id"
        in review(call, a, payload(call, a, data, customer=cid))[0]["errors"][0]["message"]
    )


def test_payment_batch_rolls_back_on_storage_failure(api):
    call, path = api
    a = org(call, "alice")
    _, commit = review(call, a, payload(call, a))
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TRIGGER reject_second BEFORE INSERT ON qs_imported_payments
                      WHEN NEW.transaction_id='TX-102' BEGIN SELECT RAISE(ABORT,'test'); END""")
    call("alice", "POST", a + "/imports", commit, 409)
    assert not call("alice", "GET", a + "/customers")
    assert not call("alice", "GET", a + "/imports")["items"]
    assert not call("alice", "GET", a + "/transactions")["items"]


def test_batch_limit_and_paging(api):
    call, _ = api
    a = org(call, "alice")
    content = HEADER + "\n" + "\n".join(FIRST.replace("101", str(i)) for i in range(1000))
    preview, commit = review(call, a, payload(call, a, content))
    assert len(preview["sample"]) == 5 and preview["added"] == 1000
    cid = call("alice", "POST", a + "/imports", commit, 201)["customer_id"]
    assert review(call, a, payload(call, a, content, customer=cid))[0]["skipped"] == 1000


def imported_result(api, content, complaint):
    call, _ = api
    root = org(call, "alice")
    _, commit = review(call, root, payload(call, root, content))
    cid = call("alice", "POST", root + "/imports", commit, 201)["customer_id"]
    ticket = call(
        "alice", "POST", root + "/tickets", {"customer_id": cid, "complaint": complaint}, 201
    )
    return call(
        "alice", "POST", root + "/tickets/" + ticket["ticket_id"] + "/investigate", status=201
    )


@pytest.mark.parametrize(
    "status,order", [("failed", "ORDER-2"), ("pending", "ORDER-2"), ("success", "ORDER-4")]
)
def test_retries_and_separate_orders_are_not_duplicate_charges(api, status, order):
    other = SECOND.replace("102", "104").replace("success", status).replace("ORDER-2", order)
    result = imported_result(
        api, "\n".join([HEADER, SECOND, other]), "I was charged twice, PAY-102."
    )
    assert result["relevant_transaction_id"] == "TX-102"
    assert result["evidence_verdict"] == "inconsistent"
    assert "duplicate_detected" not in result["reason_codes"]


@pytest.mark.parametrize(
    "complaint,reason",
    [
        ("My shopping refund hasn't arrived, PAY-102.", "refund_already_recorded"),
        ("Merchant settlement delay for PAY-102.", "settlement_not_pending"),
    ],
)
def test_completed_payment_adjustments_are_visible(api, complaint, reason):
    result = imported_result(api, SAMPLE.replace("settled,pending", "settled,completed"), complaint)
    assert reason in result["reason_codes"] and result["human_review_required"]


def test_csv_fraud_escalation_and_verification(api):
    result = imported_result(api, SAMPLE, "A caller asked for my PIN about PAY-101.")
    assert "Fraud Risk" in result["recommended_next_action"]
    assert "provider record" in result["recommended_next_action"]
    assert "hold" not in result["customer_reply"]


@pytest.mark.parametrize("suffix", [".part", "/2", ":extra"])
def test_csv_reference_is_not_a_prefix_match(api, suffix):
    result = imported_result(api, SAMPLE, "Please check PAY-101" + suffix)
    assert result["relevant_transaction_id"] is None
