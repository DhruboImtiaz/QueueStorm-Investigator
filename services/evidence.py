"""Module handling evidence verification, dynamic confidence scoring, and reason code generation."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from models.request_models import Transaction
from models.response_models import CaseType, EvidenceVerdict


def safe_parse_datetime(ts_str: str) -> Optional[datetime]:
    """Safely parse datetime without crashing.

    Args:
        ts_str: ISO format timestamp.

    Returns:
        Optional[datetime]: Datetime object or None.
    """
    if not ts_str:
        return None
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except Exception:
        return None


def calculate_base_confidence(
    matched_txn: Transaction,
    parsed_complaint: Dict[str, Any],
    reason_codes: List[str],
) -> float:
    """Calculate baseline confidence score based on match characteristics.

    Args:
        matched_txn: The matched Transaction.
        parsed_complaint: The parsed entities dictionary.
        reason_codes: The list of reason codes being populated.

    Returns:
        float: Calculated confidence.
    """
    amount_matched = False
    if parsed_complaint.get("amounts"):
        amount_matched = any(
            abs(matched_txn.amount - amt) < 0.01 for amt in parsed_complaint["amounts"]
        )
        if amount_matched:
            reason_codes.append("amount_match")

    type_matched = False
    txn_type = matched_txn.type.lower() if matched_txn.type else ""
    if parsed_complaint.get("types") and any(
        t in txn_type or txn_type in t for t in parsed_complaint["types"]
    ):
        type_matched = True

    status_matched = False
    txn_status = matched_txn.status.lower() if matched_txn.status else ""
    if parsed_complaint.get("statuses") and any(
        s in txn_status or txn_status in s for s in parsed_complaint["statuses"]
    ):
        status_matched = True
        reason_codes.append("status_match")

    matches = sum([amount_matched, type_matched, status_matched])

    if matches == 3:
        return 0.96  # Exact match range: 0.95–0.99
    if matches == 2:
        return 0.88  # Strong evidence range: 0.80–0.94
    if matches == 1:
        return 0.70  # Partial evidence range: 0.60–0.79

    reason_codes.append("ambiguous_evidence")
    return 0.45  # Weak evidence range: 0.30–0.59


def evaluate_evidence(
    parsed_complaint: Dict[str, Any],
    matched_txn: Optional[Transaction],
    history: List[Transaction],
    case_type: CaseType,
) -> Tuple[EvidenceVerdict, float, List[str]]:
    """Evaluate evidence quality and generate verdict, confidence, and reason codes.

    Args:
        parsed_complaint: Dictionary of parsed complaint entities.
        matched_txn: The matched Transaction or None.
        history: The list of transaction history logs.
        case_type: The classified CaseType.

    Returns:
        Tuple[EvidenceVerdict, float, List[str]]: verdict, confidence, and reason codes.
    """
    reason_codes: List[str] = []

    # 1. Check Phishing/Social Engineering first (does not require transaction match)
    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        reason_codes.extend(["phishing_detected", "fraud_keywords"])
        if matched_txn:
            reason_codes.append("transaction_match")
            if matched_txn.amount > 50000.0:
                reason_codes.append("high_amount")
        return EvidenceVerdict.CONSISTENT, 0.97, reason_codes

    # 2. Check Empty/Missing History
    if not history:
        reason_codes.extend(["insufficient_history", "ambiguous_evidence", "confidence_low"])
        return EvidenceVerdict.INSUFFICIENT_DATA, 0.15, reason_codes

    # 3. Check No Transaction Matched
    if not matched_txn:
        reason_codes.extend(["ambiguous_evidence", "confidence_low"])
        return EvidenceVerdict.INSUFFICIENT_DATA, 0.25, reason_codes

    # 4. Evaluate matched transaction
    reason_codes.append("transaction_match")
    if matched_txn.amount > 50000.0:
        reason_codes.append("high_amount")

    # Calculate baseline confidence
    confidence = calculate_base_confidence(matched_txn, parsed_complaint, reason_codes)
    verdict = EvidenceVerdict.CONSISTENT

    # 5. Check Case Specific Rules & Deduce/Increase Evidence Quality
    if case_type == CaseType.WRONG_TRANSFER:
        reason_codes.append("wrong_transfer")
        # Check familiar recipient pattern (>= 3 successful transfers to same counterparty)
        recipient_history = [
            t
            for t in history
            if t.transaction_id != matched_txn.transaction_id
            and t.status
            and t.status.lower() in ["success", "completed"]
            and t.type
            and t.type.lower() in ["transfer", "send", "sent"]
            and t.counterparty
            and t.counterparty.lower() == matched_txn.counterparty.lower()
        ]
        if len(recipient_history) >= 3:
            verdict = EvidenceVerdict.INCONSISTENT
            confidence = max(confidence - 0.25, 0.35)  # Contradictory evidence -> lower confidence
            reason_codes.extend(["recipient_pattern", "ambiguous_evidence"])
        else:
            confidence = min(confidence + 0.02, 0.99)

    elif case_type == CaseType.PAYMENT_FAILED:
        reason_codes.append("payment_failed")
        txn_status = matched_txn.status.lower() if matched_txn.status else ""
        if txn_status in ["failed", "declined"]:
            confidence = min(confidence + 0.02, 0.99)
        else:
            # User claims failure but logs indicate success (contradictory)
            verdict = EvidenceVerdict.INCONSISTENT
            confidence = max(confidence - 0.30, 0.40)
            reason_codes.append("ambiguous_evidence")

    elif case_type == CaseType.DUPLICATE_PAYMENT:
        # Search for exact duplication details in logs
        duplicates = []
        matched_dt = safe_parse_datetime(matched_txn.timestamp)
        if matched_dt:
            for t in history:
                if t.transaction_id == matched_txn.transaction_id:
                    continue
                t_dt = safe_parse_datetime(t.timestamp)
                if not t_dt:
                    continue
                if (
                    t.amount == matched_txn.amount
                    and t.type
                    and matched_txn.type
                    and t.type.lower() == matched_txn.type.lower()
                    and t.counterparty
                    and matched_txn.counterparty
                    and t.counterparty.lower() == matched_txn.counterparty.lower()
                    and abs((t_dt - matched_dt).total_seconds()) <= 86400
                ):
                    duplicates.append(t)

        if duplicates:
            verdict = EvidenceVerdict.CONSISTENT
            confidence = min(confidence + 0.05, 0.99)  # Strong support
            reason_codes.append("duplicate_detected")
        else:
            # User claims duplicate charge but no second transaction is found
            verdict = EvidenceVerdict.INCONSISTENT
            confidence = max(confidence - 0.25, 0.35)
            reason_codes.append("ambiguous_evidence")

    elif case_type == CaseType.REFUND_REQUEST:
        reason_codes.append("refund_request")
        txn_status = matched_txn.status.lower() if matched_txn.status else ""
        if txn_status in ["success", "completed"]:
            confidence = min(confidence + 0.02, 0.99)
        else:
            # Refunding a transaction that already failed is contradictory
            verdict = EvidenceVerdict.INCONSISTENT
            confidence = max(confidence - 0.30, 0.38)
            reason_codes.append("ambiguous_evidence")

    elif case_type == CaseType.MERCHANT_SETTLEMENT_DELAY:
        txn_type = matched_txn.type.lower() if matched_txn.type else ""
        if "payment" in txn_type or "merchant" in txn_type:
            reason_codes.append("merchant_match")
            confidence = min(confidence + 0.01, 0.99)
        else:
            verdict = EvidenceVerdict.INCONSISTENT
            confidence = max(confidence - 0.20, 0.40)
            reason_codes.append("ambiguous_evidence")

    elif case_type == CaseType.AGENT_CASH_IN_ISSUE:
        txn_type = matched_txn.type.lower() if matched_txn.type else ""
        if "cash" in txn_type or "agent" in txn_type:
            confidence = min(confidence + 0.01, 0.99)
        else:
            verdict = EvidenceVerdict.INCONSISTENT
            confidence = max(confidence - 0.20, 0.40)
            reason_codes.append("ambiguous_evidence")

    # 6. Apply Global Pattern Enhancements
    # Multiple failed payments in history support claims of system payment errors
    failed_history = [
        t
        for t in history
        if t.status and t.status.lower() in ["failed", "declined"]
    ]
    if len(failed_history) >= 2 and case_type == CaseType.PAYMENT_FAILED:
        confidence = min(confidence + 0.03, 0.99)

    # Clamp confidence score
    confidence = max(0.0, min(1.0, confidence))

    if confidence < 0.60:
        reason_codes.append("confidence_low")

    # 7. Deduplicate reason codes preserving original ordering
    seen = set()
    deduped_reason_codes = [c for c in reason_codes if not (c in seen or seen.add(c))]

    return verdict, confidence, deduped_reason_codes
