"""Account-scoped investigation and history endpoints."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from auth import authorized
from fastapi import APIRouter, Depends
from models.request_models import TicketAnalyzeRequest, Transaction
from models.response_models import TicketAnalyzeResponse
from pydantic import BaseModel, ConfigDict, Field
from services.investigation import investigate

router = APIRouter(prefix="/investigations")


class Ticket(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    ticket_id: str = Field(min_length=1, max_length=128, pattern=r"^[\w.-]+$")
    complaint: str = Field(min_length=1, max_length=8000)


class Match(BaseModel):
    transaction_id: str
    score: int
    points: dict[str, int]


class Result(TicketAnalyzeResponse):
    investigation_id: str
    created_at: datetime
    candidates: list[Match]
    confidence_points: dict[str, int]


def run_investigation(
    ticket, account, execute, now, *, workspace_customer: tuple[str, str] | None = None
) -> Result:
    sources = set()
    if account is None and workspace_customer is not None:
        org, customer = workspace_customer
        rows = execute(
            """SELECT transaction_id, occurred_at AS timestamp, kind AS type,
                      amount_minor, counterparty, status, gateway, payment_reference, order_id,
                      settlement_status, refund_status, 'simulator' AS source
               FROM qs_simulated_payments WHERE org_id=:org AND customer_id=:cid
               UNION ALL
               SELECT transaction_id,occurred_at,kind,amount_minor,counterparty,status,gateway,
                      payment_reference,order_id,settlement_status,refund_status,'csv'
               FROM qs_imported_payments WHERE org_id=:org AND customer_id=:cid""",
            {"org": org, "cid": customer},
        )
    else:
        rows = execute(
            """SELECT transaction_id, occurred_at AS timestamp, kind AS type,
                  amount_minor, counterparty, status, gateway, payment_reference, order_id
           FROM qs_transactions WHERE account_id = :account""",
            {"account": account},
        )
    history = []
    for row in rows:
        data = dict(row)
        sources.add(data.pop("source", "account"))
        data["amount"] = Decimal(data.pop("amount_minor")).scaleb(-2)
        history.append(Transaction(**data))
    request = TicketAnalyzeRequest(**ticket.model_dump(), transaction_history=history)
    response, ranked, points = investigate(request, now.date(), explain=True)
    if "csv" in sources:
        response.human_review_required = True
        response.reason_codes.append("unverified_csv_history")
        response.agent_summary = "Unverified CSV history. " + response.agent_summary
        response.recommended_next_action += (
            " Verify the imported payment against the original provider record before resolving."
        )
    if "simulator" in sources:
        response.reason_codes.append("simulated_history")
        response.agent_summary = "Simulated payment history. " + response.agent_summary
    candidates = [
        Match(transaction_id=c.transaction.transaction_id, score=c.score, points=c.points)
        for c in ranked[:5]
        if c.score > 0
    ]
    return Result(
        **response.model_dump(),
        investigation_id=str(uuid4()),
        created_at=now,
        candidates=candidates,
        confidence_points=points,
    )


@router.post("", status_code=201)
def create(ticket: Ticket, access=Depends(authorized, scope="function")) -> Result:
    now = datetime.now(UTC)
    account, execute = access
    result = run_investigation(ticket, account, execute, now)
    execute(
        """INSERT INTO qs_investigations
           (investigation_id, account_id, ticket_id, created_at, result_json)
           VALUES (:id, :account, :ticket, :created, :result)""",
        {
            "id": result.investigation_id,
            "account": account,
            "ticket": ticket.ticket_id,
            "created": now.isoformat(),
            "result": result.model_dump_json(),
        },
    )
    return result


@router.get("/{ticket_id}")
def history(ticket_id: str, access=Depends(authorized, scope="function")) -> list[Result]:
    account, execute = access
    rows = execute(
        """SELECT result_json FROM qs_investigations
           WHERE account_id = :account AND ticket_id = :ticket
           ORDER BY created_at DESC, investigation_id DESC LIMIT 50""",
        {"account": account, "ticket": ticket_id},
    )
    return [Result.model_validate_json(row["result_json"]) for row in rows]
