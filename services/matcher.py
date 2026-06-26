"""Module containing the parsing and transaction scoring matching engine with Bangla/Banglish support."""

import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional
from models.request_models import Transaction

# Constants
REFERENCE_DATE = date(2026, 6, 26)
MATCHING_THRESHOLD = 30


def safe_parse_datetime(ts_str: str) -> datetime:
    """Safely parse ISO timestamps, falling back to a default datetime on parse failure.

    Args:
        ts_str: Raw timestamp string.

    Returns:
        datetime: Parsed datetime object.
    """
    if not ts_str:
        return datetime.combine(REFERENCE_DATE, datetime.min.time())
    try:
        # Standard ISO 8601 parsing, replacing Z with UTC offset
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except Exception:
        # Fallback to reference date start of day on malformed dates
        return datetime.combine(REFERENCE_DATE, datetime.min.time())


def parse_complaint(complaint: str) -> Dict[str, Any]:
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
    amounts: List[float] = []
    # Match numbers like 5000, 50,000, 250.00
    raw_numbers = re.findall(r"\b\d+(?:,\d{3})*(?:\.\d+)?\b", complaint_lower)
    for num in raw_numbers:
        try:
            val = float(num.replace(",", ""))
            amounts.append(val)
        except ValueError:
            pass

    # Match shorthand 'k' for thousands (e.g. 5k, 50k)
    k_numbers = re.findall(r"\b(\d+)\s*k\b", complaint_lower)
    for num in k_numbers:
        try:
            amounts.append(float(num) * 1000.0)
        except ValueError:
            pass

    # 2. Extract transaction types (Bangla/Banglish support)
    types: List[str] = []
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
    statuses: List[str] = []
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
    for hr_str, _, ampm in hour_matches:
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


def evaluate_time_match(txn_dt: datetime, time_refs: Dict[str, Any]) -> bool:
    """Check if the transaction datetime matches any parsed time references.

    Args:
        txn_dt: Parsed transaction datetime.
        time_refs: Parsed time references from complaint.

    Returns:
        bool: True if there is a match, False otherwise.
    """
    txn_date = txn_dt.date()
    txn_hour = txn_dt.hour

    if time_refs["today"] and txn_date == REFERENCE_DATE:
        return True
    if time_refs["yesterday"] and txn_date == (REFERENCE_DATE - timedelta(days=1)):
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


def score_transaction(
    txn: Transaction, complaint: str, parsed: Dict[str, Any]
) -> int:
    """Calculate similarity score between a single transaction and the complaint.

    Args:
        txn: The Transaction to evaluate.
        complaint: The raw complaint text.
        parsed: The parsed entities dictionary.

    Returns:
        int: The matching score.
    """
    score = 0
    txn_dt = safe_parse_datetime(txn.timestamp)

    # 1. Exact amount match (+50)
    if any(abs(txn.amount - amt) < 0.01 for amt in parsed["amounts"]):
        score += 50

    # 2. Type match (+30)
    txn_type_lower = txn.type.lower() if txn.type else ""
    if any(t in txn_type_lower or txn_type_lower in t for t in parsed["types"]):
        score += 30

    # 3. Time reference matches (+20)
    if evaluate_time_match(txn_dt, parsed["time_refs"]):
        score += 20

    # 4. Counterparty mentioned (+15)
    if txn.counterparty and txn.counterparty.lower() in complaint.lower():
        score += 15

    # 5. Status matches (+20)
    txn_status_lower = txn.status.lower() if txn.status else ""
    if any(s in txn_status_lower or txn_status_lower in s for s in parsed["statuses"]):
        score += 20

    # 6. Recent transaction (+10)
    # Checks if transaction is within 3 days of REFERENCE_DATE
    if 0 <= (REFERENCE_DATE - txn_dt.date()).days <= 3:
        score += 10

    return score


def find_best_transaction(
    complaint: str, transaction_history: Optional[List[Transaction]]
) -> Optional[Transaction]:
    """Score the transaction history and return the most relevant transaction.

    On matching ties, selects the most recent transaction.

    Args:
        complaint: Raw customer complaint string.
        transaction_history: List of transaction history items.

    Returns:
        Optional[Transaction]: The matched transaction or None.
    """
    if not transaction_history:
        return None

    # Tie-breaking: Sort descending by timestamp beforehand
    # python sort is stable, so iterating afterwards preserves this ordering
    sorted_history = sorted(
        transaction_history,
        key=lambda x: safe_parse_datetime(x.timestamp),
        reverse=True,
    )

    parsed = parse_complaint(complaint)
    best_txn: Optional[Transaction] = None
    max_score = -1

    for txn in sorted_history:
        score = score_transaction(txn, complaint, parsed)
        # Strict inequality ensures we keep the first/newest on tie matches
        if score > max_score:
            max_score = score
            best_txn = txn

    if max_score >= MATCHING_THRESHOLD:
        return best_txn

    return None
