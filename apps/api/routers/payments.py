"""Workspace payment explorer and isolated synthetic support cases."""

import time
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Query
from pydantic import Field
from routers.workspaces import Form, User, key
from services.simulator import Scenario, simulate

router = APIRouter(prefix="/v1/organizations/{org}")


class Simulation(Form):
    scenario: Scenario
    count: int = Field(default=1, ge=1, le=20, strict=True)
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


@router.post("/simulations", status_code=201)
def generate(org: str, body: Simulation, user: User):
    user.require(org, "owner", "manager")
    cases = []
    for _ in range(body.count):
        cid = key()
        prefix = cid[:8].upper()
        ticket = f"QS-{prefix}"
        rows, complaint, target = simulate(
            body.scenario, prefix, datetime.now(UTC), int(body.amount * 100)
        )
        args = {"org": org, "cid": cid, "tid": ticket}
        user.sql(
            "INSERT INTO qs_customers(org_id,customer_id,name) VALUES (:org,:cid,:name)",
            {**args, "name": f"Demo customer {prefix}"},
        )
        user.sql(
            """INSERT INTO qs_tickets(org_id,ticket_id,customer_id,complaint,status,created_at)
               VALUES (:org,:tid,:cid,:complaint,'open',:at)""",
            {**args, "complaint": complaint, "at": int(time.time())},
        )
        user.sql(
            """INSERT INTO qs_simulated_payments
               (org_id,customer_id,transaction_id,order_id,gateway,payment_reference,
                occurred_at,kind,amount_minor,currency,counterparty,status,settlement_status,refund_status)
               VALUES (:org,:cid,:transaction_id,:order_id,:gateway,:payment_reference,
                :occurred_at,:kind,:amount_minor,:currency,:counterparty,:status,:settlement_status,:refund_status)""",
            [{**args, **row} for row in rows],
        )
        user.sql(
            """INSERT INTO qs_simulation_labels
               (org_id,ticket_id,customer_id,expected_transaction_id,scenario,created_by)
               VALUES (:org,:tid,:cid,:target,:scenario,:uid)""",
            {**args, "target": target, "scenario": body.scenario, "uid": user.uid},
        )
        cases.append({"ticket_id": ticket, "customer_id": cid, "payments": len(rows)})
    return {"cases": cases}


@router.get("/transactions")
def transactions(
    org: str,
    user: User,
    q: str = Query("", max_length=100),
    customer_id: str | None = Query(None, max_length=64),
    offset: int = Query(0, ge=0, le=1000000),
):
    user.require(org, "owner", "manager")
    # Legacy accounts have no stored currency or settlement details. Never infer those values.
    args = {"org": org, "offset": offset}
    filters = []
    if customer_id:
        filters.append("customer_id=:cid")
        args["cid"] = customer_id
    if q.strip():
        fields = (
            "transaction_id",
            "order_id",
            "payment_reference",
            "customer",
            "counterparty",
            "gateway",
            "status",
        )
        filters.append(
            "(" + " OR ".join(f"lower({name}) LIKE :needle ESCAPE '!'" for name in fields) + ")"
        )
        args["needle"] = (
            "%" + q.strip().lower().replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        )
    where = " WHERE " + " AND ".join(filters) if filters else ""
    rows = user.all(
        """WITH payments AS (
            SELECT c.customer_id,c.name AS customer,p.transaction_id,p.order_id,p.gateway,
            p.payment_reference,p.occurred_at,p.kind,p.amount_minor,p.counterparty,p.status,
            p.currency,p.settlement_status,p.refund_status,'simulator' AS source
            FROM qs_simulated_payments p JOIN qs_customers c
            ON c.org_id=p.org_id AND c.customer_id=p.customer_id
            WHERE c.org_id=:org AND c.account_id IS NULL
            UNION ALL
            SELECT c.customer_id,c.name,i.transaction_id,i.order_id,i.gateway,
            i.payment_reference,i.occurred_at,i.kind,i.amount_minor,i.counterparty,i.status,
            i.currency,i.settlement_status,i.refund_status,'csv'
            FROM qs_imported_payments i JOIN qs_customers c
            ON c.org_id=i.org_id AND c.customer_id=i.customer_id
            WHERE c.org_id=:org AND c.account_id IS NULL
            UNION ALL
            SELECT c.customer_id,c.name,t.transaction_id,t.order_id,t.gateway,t.payment_reference,
            t.occurred_at,t.kind,t.amount_minor,t.counterparty,t.status,NULL,NULL,NULL,'account'
            FROM qs_transactions t JOIN qs_customers c ON t.account_id=c.account_id
            WHERE c.org_id=:org
        ) SELECT * FROM payments"""
        + where
        + " ORDER BY occurred_at DESC,customer_id,transaction_id LIMIT 26 OFFSET :offset",
        **args,
    )
    for row in rows:
        row["amount"] = str(Decimal(row.pop("amount_minor")).scaleb(-2))
    return {"items": rows[:25], "has_more": len(rows) > 25}
