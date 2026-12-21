"""Workspace-scoped comparisons and one auditable decision per discrepancy."""

import json
import time

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import Field
from reconciliation_worker import dispatch
from routers.workspaces import Form, User, key
from services.cases import intake
from services.payment_csv import MAX_BYTES
from services.reconciliation import parse

router = APIRouter(prefix="/v1/organizations/{org}/reconciliations")


class Upload(Form):
    title: str = Field(min_length=1, max_length=80)
    orders: str = Field(min_length=1, max_length=MAX_BYTES)
    payments: str = Field(min_length=1, max_length=MAX_BYTES)
    settlements: str | None = Field(default=None, min_length=1, max_length=MAX_BYTES)


class Decision(Form):
    note: str = Field(min_length=1, max_length=800)
    create_ticket: bool = False
    customer_id: str | None = Field(default=None, min_length=1, max_length=64)


@router.post("", status_code=202)
def start(org: str, body: Upload, user: User, tasks: BackgroundTasks):
    user.require(org, "owner", "manager")
    inputs = {}
    for kind in ("orders", "payments", "settlements"):
        if raw := getattr(body, kind):
            try:
                inputs[kind] = parse(kind, raw)
            except ValueError as exc:
                raise HTTPException(422, f"{kind.title()}: {exc}") from exc
    run_id = key()
    user.sql(
        """INSERT INTO qs_reconciliations
        (org_id,run_id,title,created_by,created_at,status,inputs)
        VALUES(:org,:run,:title,:uid,:at,'queued',:inputs)""",
        dict(
            org=org,
            run=run_id,
            title=body.title,
            uid=user.uid,
            at=int(time.time()),
            inputs=json.dumps(inputs),
        ),
    )
    tasks.add_task(dispatch, org, run_id, user.uid)
    return {"run_id": run_id}


@router.get("")
def history(org: str, user: User):
    user.require(org, "owner", "manager")
    return user.all(
        """SELECT run_id,title,created_at,status FROM qs_reconciliations
           WHERE org_id=:org ORDER BY created_at DESC,run_id DESC""",
        org=org,
    )


def lookup(org, run_id, user):
    user.require(org, "owner", "manager")
    run = user.one(
        """SELECT run_id,title,created_at,created_by,status,report FROM qs_reconciliations
           WHERE org_id=:org AND run_id=:run""",
        org=org,
        run=run_id,
    )
    if not run:
        raise HTTPException(404, "Comparison not found")
    return run


@router.get("/{run_id}")
def detail(org: str, run_id: str, user: User):
    run = lookup(org, run_id, user)
    if run["report"]:
        run["report"] = json.loads(run["report"])
        for review in user.all(
            """SELECT row_id,note,ticket_id,reviewed_at,reviewed_by
               FROM qs_reconciliation_reviews WHERE org_id=:org AND run_id=:run""",
            org=org,
            run=run_id,
        ):
            run["report"]["rows"][review["row_id"] - 1]["review"] = review
    return run


@router.post("/{run_id}/retry", status_code=202)
def retry(org: str, run_id: str, user: User, tasks: BackgroundTasks):
    run = lookup(org, run_id, user)
    if (
        run["status"] != "queued"
        or run["created_by"] != user.uid
        or time.time() - run["created_at"] < 60
    ):
        raise HTTPException(409, "Only the uploader can retry a pending run after one minute.")
    tasks.add_task(dispatch, org, run_id, user.uid)
    return {"run_id": run_id}


def create_ticket(user, org, run_id, row, body):
    cid = body.customer_id
    if cid:
        if not user.one(
            "SELECT customer_id FROM qs_customers WHERE org_id=:org AND customer_id=:cid",
            org=org,
            cid=cid,
        ):
            raise HTTPException(422, "Choose a customer from this workspace.")
    else:
        cid = key()
        name = row.get("customer_id") or "Reconciliation " + run_id[:8]
        user.sql(
            "INSERT INTO qs_customers(org_id,customer_id,name) VALUES (:org,:cid,:name)",
            dict(org=org, cid=cid, name=name),
        )
    tid = "QS-" + key()[:8].upper()
    fields = (
        "transaction_id",
        "payment_reference",
        "order_id",
        "gateway",
        "amount",
        "expected",
        "status",
        "order_status",
        "settlement",
        "settled_amount",
        "refund",
    )
    evidence = ", ".join(f"{k.replace('_', ' ')} {row[k]}" for k in fields if row.get(k))
    complaint = (
        f"Payment reconciliation: {', '.join(row['issues'])}. {evidence} (BDT). "
        f"{body.note}\nRun {run_id}, row {row['row_id']}. Verify before taking action."
    )
    intake(user, org, tid, cid, complaint)
    return tid


@router.post("/{run_id}/reviews/{row_id}", status_code=201)
def review(org: str, run_id: str, row_id: int, body: Decision, user: User):
    run = lookup(org, run_id, user)
    if not run["report"]:
        raise HTTPException(409, "Wait for the comparison to complete.")
    rows = json.loads(run["report"])["rows"]
    if not 1 <= row_id <= len(rows) or not rows[row_id - 1]["issues"]:
        raise HTTPException(422, "Choose a discrepancy from this report.")
    row = rows[row_id - 1]
    ticket = create_ticket(user, org, run_id, row, body) if body.create_ticket else None
    # A concurrent duplicate rolls back the ticket, customer and investigation together.
    return user.one(
        """INSERT INTO qs_reconciliation_reviews
           (org_id,run_id,row_id,reviewed_by,reviewed_at,note,ticket_id)
           VALUES(:org,:run,:row,:uid,:at,:note,:ticket)
           RETURNING row_id,note,ticket_id,reviewed_at,reviewed_by""",
        org=org,
        run=run_id,
        row=row_id,
        uid=user.uid,
        at=int(time.time()),
        note=body.note,
        ticket=ticket,
    )
