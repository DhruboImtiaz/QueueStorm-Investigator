"""Shared workflow for staff, simulated tickets and the customer portal."""

import time
from datetime import UTC, datetime

from fastapi import HTTPException
from routers.investigations import Ticket, run_investigation

SLA_HOURS = {"critical": 1, "high": 4, "medium": 24, "low": 48}
STAGES = {
    "awaiting_customer": "assigned",
    "escalated": "assigned",
    "closed": "resolved",
    "reopened": "open",
}


def event(user, org, tid, revision, action, previous, state, reason):
    user.sql(
        """INSERT INTO qs_case_events
       (org_id,ticket_id,revision,actor,action,previous_state,next_state,reason,created_at)
       VALUES (:org,:tid,:rev,:actor,:action,:prev,:state,:reason,:at)""",
        dict(
            org=org,
            tid=tid,
            rev=revision,
            actor=user.uid,
            action=action,
            prev=previous,
            state=state,
            reason=reason,
            at=int(time.time()),
        ),
    )


def transition(user, org, t, action, state, reason, *, assignee=None, resolution=None):
    """Apply state and audit record atomically, refusing a stale concurrent write."""
    tid = t["ticket_id"]
    status = STAGES.get(state, state)
    rev = t["revision"] + 1
    row = user.one(
        """UPDATE qs_tickets SET status=:status,stage=:stage,assignee=:assigned,
        resolution=:resolution,revision=:rev,reopened_at=coalesce(:restart,reopened_at)
        WHERE org_id=:org AND ticket_id=:tid AND revision=:previous RETURNING status""",
        org=org,
        tid=tid,
        previous=t["revision"],
        rev=rev,
        status=status,
        stage=state if state in STAGES else None,
        assigned=None if status == "open" else (assignee or t["assignee"]),
        resolution=resolution if status in ("resolved", "review") else None,
        restart=int(time.time()) if state == "reopened" else None,
    )
    if not row:
        raise HTTPException(409, "This ticket changed. Refresh before continuing.")
    event(user, org, tid, rev, action, t["status"], state, reason)
    return {"status": state, "revision": rev}


def analyze(user, org, t):
    tid = t["ticket_id"]
    result = run_investigation(
        Ticket(ticket_id=tid, complaint=t["complaint"]),
        t["account_id"],
        user.sql,
        datetime.now(UTC),
        workspace_customer=(org, t["customer_id"]),
    )
    args = {"org": org, "tid": tid, "id": result.investigation_id}
    user.sql(
        """INSERT INTO qs_ticket_investigations
        (org_id,ticket_id,investigation_id,investigator,result_json,created_at)
        VALUES (:org,:tid,:id,:uid,:result,:at)""",
        {**args, "uid": user.uid, "result": result.model_dump_json(), "at": time.time_ns()},
    )
    for reason in set(result.reason_codes):
        user.sql(
            """INSERT INTO qs_evidence (org_id,ticket_id,investigation_id,reason)
             VALUES (:org,:tid,:id,:reason)""",
            {**args, "reason": reason},
        )
    return result


def intake(user, org, tid, cid, complaint, portal=None):
    user.sql(
        """INSERT INTO qs_tickets
        (org_id,ticket_id,customer_id,complaint,status,created_at,portal_id,requester)
        VALUES (:org,:tid,:cid,:complaint,'open',:at,:portal,:requester)""",
        dict(
            org=org,
            tid=tid,
            cid=cid,
            complaint=complaint,
            at=int(time.time()),
            portal=portal,
            requester=user.uid if portal else None,
        ),
    )
    customer = user.one(
        "SELECT account_id FROM qs_customers WHERE org_id=:org AND customer_id=:cid",
        org=org,
        cid=cid,
    )
    event(user, org, tid, 0, "created", None, "open", user.email if portal else "Staff intake")
    analyze(user, org, dict(ticket_id=tid, customer_id=cid, complaint=complaint, **customer))


def timeline(user, org, t):
    args = dict(org=org, cid=t["customer_id"])
    if t["account_id"]:
        return user.all(
            """SELECT transaction_id,order_id,occurred_at,amount_minor,counterparty,
          status,gateway,payment_reference,NULL AS settlement_status,NULL AS refund_status,
          NULL AS currency,'account' AS source FROM qs_transactions
          WHERE account_id=:account ORDER BY occurred_at DESC,transaction_id""",
            account=t["account_id"],
        )
    return user.all(
        """SELECT transaction_id,order_id,occurred_at,amount_minor,counterparty,
          status,gateway,payment_reference,settlement_status,refund_status,currency,'csv' AS source
          FROM qs_imported_payments WHERE org_id=:org AND customer_id=:cid
          UNION ALL SELECT transaction_id,order_id,occurred_at,amount_minor,counterparty,
          status,gateway,payment_reference,settlement_status,refund_status,currency,'simulator'
          FROM qs_simulated_payments WHERE org_id=:org AND customer_id=:cid
          ORDER BY occurred_at DESC,transaction_id""",
        **args,
    )
