"""Module containing the parsing and transaction scoring matching engine with Bangla/Banglish support."""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from models.request_models import Transaction

# Constants
MATCHING_THRESHOLD = 30


def safe_parse_datetime(value: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(value)
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except (TypeError, ValueError):
        return None


def parse_complaint(complaint: str) -> dict[str, Any]:
    """Parse a customer complaint and extract key details deterministically.

    Supports English, Bangla, and Banglish text expressions.

    Args:
        complaint: The customer's text complaint.

    Returns:
        Dict: Extracted entities (amounts, types, statuses, time references).
    """
    if not complaint or not complaint.strip():
        return {
            "amounts": [],
            "types": [],
            "statuses": [],
            "time_refs": {
                "today": False,
                "yesterday": False,
                "morning": False,
                "afternoon": False,
                "evening": False,
                "night": False,
                "hours": [],
            },
        }

    complaint_lower = complaint.lower()

    # 1. Extract amounts
    # Exclude times and reference suffixes such as PAY-123 from monetary evidence.
    amounts = []
    pattern = r"(?<![\w:.-])(\d+(?:,\d{3})*(?:\.\d+)?)(?:\s*(k))?\b(?!:\d)"
    for num, suffix in re.findall(pattern, complaint_lower):
        amount = Decimal(num.replace(",", ""))
        amounts.append(amount * 1000 if suffix else amount)

    # 2. Extract transaction types (Bangla/Banglish support)
    types: list[str] = []
    if any(
        keyword in complaint_lower
        for keyword in ["transfer", "send", "sent", "wire", "vul send", "bhul send", "ভুল"]
    ):
        types.append("transfer")
    if any(
        keyword in complaint_lower
        for keyword in ["pay", "payment", "paid", "merchant", "shop", "buy", "bought"]
    ):
        types.extend(["payment", "merchant_payment"])
    if any(
        keyword in complaint_lower
        for keyword in ["cash in", "cash-in", "deposit", "ক্যাশ ইন", "এজেন্ট"]
    ):
        types.append("cash_in")
    if any(
        keyword in complaint_lower
        for keyword in ["cash out", "cash-out", "withdraw", "withdrawal", "উইথড্র"]
    ):
        types.append("cash_out")

    # 3. Extract status indicators (Bangla/Banglish support)
    statuses: list[str] = []
    failed_keywords = [
        "failed",
        "fail",
        "declined",
        "rejected",
        "error",
        "did not go through",
        "didn't go through",
        "deducted",
        "balance kete",
        "taka kete",
        "kete nilo",
        "kete niche",
        "hoy nai",
        "hoyni",
        "টাকা কেটে",
        "কেটে",
    ]
    if any(keyword in complaint_lower for keyword in failed_keywords):
        statuses.extend(["failed", "declined"])

    success_keywords = [
        "success",
        "successful",
        "succeed",
        "succeeded",
        "completed",
        "done",
        "cleared",
        "hoyise",
        "hoyece",
    ]
    if any(keyword in complaint_lower for keyword in success_keywords):
        statuses.extend(["success", "completed"])

    # 4. Extract time references
    time_refs = {
        "today": "today" in complaint_lower or "aj" in complaint_lower,
        "yesterday": "yesterday" in complaint_lower or "gothokal" in complaint_lower,
        "morning": "morning" in complaint_lower or "sokal" in complaint_lower,
        "afternoon": "afternoon" in complaint_lower or "dupur" in complaint_lower,
        "evening": "evening" in complaint_lower or "bikal" in complaint_lower,
        "night": "night" in complaint_lower or "raat" in complaint_lower,
        "hours": [],
    }

    # Match hour patterns like 2pm, 14:00, etc.
    hour_matches = re.findall(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", complaint_lower)
    for hr_str, minutes, ampm in hour_matches:
        if not (minutes or ampm):
            continue
        try:
            hr = int(hr_str)
            if ampm:
                if ampm == "pm" and hr < 12:
                    hr += 12
                elif ampm == "am" and hr == 12:
                    hr = 0
            if 0 <= hr < 24:
                time_refs["hours"].append(hr)
        except ValueError:
            pass

    return {
        "amounts": amounts,
        "types": types,
        "statuses": statuses,
        "time_refs": time_refs,
    }


def evaluate_time_match(txn_dt: datetime, time_refs: dict[str, Any], today: date) -> bool:
    """Check if the transaction datetime matches any parsed time references.

    Args:
        txn_dt: Parsed transaction datetime.
        time_refs: Parsed time references from complaint.

    Returns:
        bool: True if there is a match, False otherwise.
    """
    txn_date = txn_dt.date()
    txn_hour = txn_dt.hour

    if time_refs["today"] and txn_date == today:
        return True
    if time_refs["yesterday"] and txn_date == (today - timedelta(days=1)):
        return True
    if time_refs["morning"] and (5 <= txn_hour < 12):
        return True
    if time_refs["afternoon"] and (12 <= txn_hour < 17):
        return True
    if time_refs["evening"] and (17 <= txn_hour < 21):
        return True
    if time_refs["night"] and (txn_hour >= 21 or txn_hour < 5):
        return True
    if any(abs(txn_hour - target_hr) <= 1 for target_hr in time_refs["hours"]):
        return True

    return False


@dataclass
class Candidate:
    transaction: Transaction
    points: dict[str, int]

    @property
    def score(self) -> int:
        return sum(self.points.values())


def rank_transactions(complaint: str, history: list[Transaction], today: date):
    parsed = parse_complaint(complaint)
    ranked = []
    for txn in history:
        points = {}
        dt = safe_parse_datetime(txn.timestamp)
        if txn.amount in parsed["amounts"]:
            points["amount"] = 50
        if txn.type.lower() in parsed["types"]:
            points["type"] = 30
        if dt and evaluate_time_match(dt, parsed["time_refs"], today):
            points["time"] = 20
        if txn.counterparty and txn.counterparty.lower() in complaint.lower():
            points["counterparty"] = 15
        if txn.status.lower() in parsed["statuses"]:
            points["status"] = 20
        if dt and 0 <= (today - dt.date()).days <= 3:
            points["recent"] = 10
        for field in ("transaction_id", "payment_reference", "order_id"):
            value = getattr(txn, field, None)
            if value and re.search(
                r"(?<![\w-])(?<!\w[./:])" + re.escape(value) + r"(?![\w-]|[./:]\w)",
                complaint,
                re.IGNORECASE,
            ):
                points[field] = 180
                break
        ranked.append(Candidate(txn, points))
    return sorted(ranked, key=lambda c: (-c.score, c.transaction.transaction_id))


def choose(ranked: list[Candidate]) -> tuple[Transaction | None, bool]:
    if (
        not ranked
        or ranked[0].score < MATCHING_THRESHOLD
        or set(ranked[0].points) <= {"recent", "time", "status"}
    ):
        return None, False
    if len(ranked) > 1 and ranked[0].score - ranked[1].score <= 10:
        return None, True
    return ranked[0].transaction, False


def find_best_transaction(complaint: str, transaction_history: list[Transaction] | None):
    return choose(rank_transactions(complaint, transaction_history or [], date.today()))[0]
