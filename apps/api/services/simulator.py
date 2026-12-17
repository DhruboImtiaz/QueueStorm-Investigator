"""Generate synthetic support cases without touching payment providers."""

from datetime import datetime, timedelta
from typing import Literal, get_args

Scenario = Literal[
    "normal",
    "failed",
    "duplicate",
    "missing_confirmation",
    "delayed_refund",
    "outage",
    "settlement_delay",
    "suspicious_activity",
]
SCENARIOS = get_args(Scenario)
MESSAGES = {
    "normal": "Could you confirm my payment?",
    "failed": "My payment failed but the balance was deducted.",
    "duplicate": "I paid once but was charged twice. Please check the second payment.",
    "missing_confirmation": "I paid the merchant but never received a confirmation.",
    "delayed_refund": "My refund has not arrived after a week.",
    "outage": "The payment gateway was down and my retries failed.",
    "settlement_delay": "Our merchant settlement is overdue for this payment.",
    "suspicious_activity": "I did not authorize this transfer. I suspect fraud.",
}


def simulate(scenario: Scenario, prefix: str, now: datetime, amount_minor: int):
    """Return payment rows, complaint and the target ID for a separate evaluation label."""
    count = {"duplicate": 2, "outage": 3}.get(scenario, 1)
    days = {"delayed_refund": 8, "settlement_delay": 4}.get(scenario, 0)
    status = "failed" if scenario in {"outage", "failed"} else "success"
    settlement = "not_applicable" if status == "failed" else "settled"
    if scenario == "settlement_delay":
        settlement = "pending"
    rows = []
    for index in range(1, count + 1):
        at = now - timedelta(days=days, seconds=45 * (count - index))
        rows.append(
            {
                "transaction_id": f"TX-{prefix}-{index}",
                "order_id": f"ORD-{prefix}",
                "gateway": "DemoPay",
                "payment_reference": f"PAY-{prefix}-{index}",
                "occurred_at": at.isoformat(),
                "kind": "transfer" if scenario == "suspicious_activity" else "payment",
                "amount_minor": amount_minor,
                "currency": "BDT",
                "counterparty": "Unknown recipient"
                if scenario == "suspicious_activity"
                else "Demo Shop",
                "status": status,
                "settlement_status": settlement,
                "refund_status": "pending" if scenario == "delayed_refund" else "none",
            }
        )
    amount = f"{amount_minor // 100}.{amount_minor % 100:02d}"
    complaint = f"{MESSAGES[scenario]} BDT {amount}, reference {rows[-1]['payment_reference']}."
    return rows, complaint, rows[-1]["transaction_id"]
