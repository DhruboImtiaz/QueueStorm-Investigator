"""Module handling department routing, severity calculation, and human review decisions."""

from typing import Optional, Tuple
from models.request_models import Transaction
from models.response_models import CaseType, Department, EvidenceVerdict, Severity
from services import safety, templates


def determine_department(case_type: CaseType) -> Department:
    """Determine the responsible department for a given case type.

    Args:
        case_type: The classified CaseType.

    Returns:
        Department: The routed department.
    """
    mapping = {
        CaseType.WRONG_TRANSFER: Department.DISPUTE_RESOLUTION,
        CaseType.PAYMENT_FAILED: Department.PAYMENTS_OPS,
        CaseType.REFUND_REQUEST: Department.CUSTOMER_SUPPORT,
        CaseType.DUPLICATE_PAYMENT: Department.PAYMENTS_OPS,
        CaseType.MERCHANT_SETTLEMENT_DELAY: Department.MERCHANT_OPERATIONS,
        CaseType.AGENT_CASH_IN_ISSUE: Department.AGENT_OPERATIONS,
        CaseType.PHISHING_OR_SOCIAL_ENGINEERING: Department.FRAUD_RISK,
        CaseType.OTHER: Department.CUSTOMER_SUPPORT,
    }
    return mapping.get(case_type, Department.CUSTOMER_SUPPORT)


def determine_severity(
    case_type: CaseType, matched_txn: Optional[Transaction]
) -> Severity:
    """Calculate severity based on case type and transaction amount.

    Args:
        case_type: The classified CaseType.
        matched_txn: The matched Transaction or None.

    Returns:
        Severity: The determined severity level.
    """
    # 1. Base severity mapping
    severity = Severity.MEDIUM
    if case_type == CaseType.REFUND_REQUEST:
        severity = Severity.LOW
    elif case_type in [CaseType.DUPLICATE_PAYMENT, CaseType.MERCHANT_SETTLEMENT_DELAY]:
        severity = Severity.MEDIUM
    elif case_type in [CaseType.WRONG_TRANSFER, CaseType.PAYMENT_FAILED]:
        severity = Severity.HIGH
    elif case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        severity = Severity.CRITICAL

    # 2. Amount-based escalation
    if matched_txn and matched_txn.amount > 50000.0:
        if severity == Severity.LOW:
            severity = Severity.MEDIUM
        elif severity == Severity.MEDIUM:
            severity = Severity.HIGH
        elif severity == Severity.HIGH:
            severity = Severity.CRITICAL

    return severity


def requires_human_review(
    case_type: CaseType,
    matched_txn: Optional[Transaction],
    verdict: EvidenceVerdict,
    confidence: float,
) -> bool:
    """Determine if manual human review is required.

    Args:
        case_type: The CaseType classification.
        matched_txn: The matched Transaction or None.
        verdict: The EvidenceVerdict.
        confidence: The confidence score.

    Returns:
        bool: True if human review is required, False otherwise.
    """
    # High risk case types always require review
    if case_type in [CaseType.WRONG_TRANSFER, CaseType.PHISHING_OR_SOCIAL_ENGINEERING]:
        return True

    # Inconsistent or highly ambiguous evidence requires review
    if verdict == EvidenceVerdict.INCONSISTENT:
        return True
    if verdict == EvidenceVerdict.INSUFFICIENT_DATA:
        return True

    # Low confidence triggers human review
    if confidence < 0.60:
        return True

    # High value transaction always requires review
    if matched_txn and matched_txn.amount > 50000.0:
        return True

    return False


def generate_response_messages(
    case_type: CaseType,
    matched_txn: Optional[Transaction],
    verdict: EvidenceVerdict,
) -> Tuple[str, str, str]:
    """Generate dynamic summaries and support copy messages via templates & safety layers.

    Args:
        case_type: The CaseType classification.
        matched_txn: The matched Transaction or None.
        verdict: The EvidenceVerdict.

    Returns:
        Tuple[str, str, str]: (agent_summary, recommended_next_action, customer_reply)
    """
    agent_summary = templates.generate_agent_summary(case_type, matched_txn, verdict)
    next_action = templates.generate_recommended_next_action(case_type, matched_txn, verdict)
    raw_reply = templates.generate_customer_reply(case_type, matched_txn, verdict)

    # Sanitize customer reply through the safety validator layer
    customer_reply = safety.sanitize_customer_reply(raw_reply)

    return agent_summary, next_action, customer_reply
