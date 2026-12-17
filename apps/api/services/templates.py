"""Module containing reusable templates for agent summaries, recommendations, and customer replies."""

from models.request_models import Transaction
from models.response_models import CaseType, EvidenceVerdict


def generate_agent_summary(
    case_type: CaseType,
    matched_txn: Transaction | None,
    verdict: EvidenceVerdict,
) -> str:
    """Generate a concise professional summary of the investigation for the agent.

    Args:
        case_type: The classified CaseType.
        matched_txn: The matched Transaction or None.
        verdict: The EvidenceVerdict.

    Returns:
        str: Agent summary text.
    """
    topic = case_type.value.replace("_", " ")
    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        return "The complaint contains signs of possible fraud. Escalate for security review."
    if not matched_txn:
        return "The available history does not identify a single matching transaction."

    summary = (
        f"Transaction {matched_txn.transaction_id} for {matched_txn.amount:.2f} "
        f"with {matched_txn.counterparty} is listed as {matched_txn.status}."
    )
    if case_type == CaseType.MERCHANT_SETTLEMENT_DELAY and matched_txn.settlement_status:
        summary += f" Settlement status is {matched_txn.settlement_status.replace('_', ' ')}."
    if case_type == CaseType.REFUND_REQUEST and matched_txn.refund_status:
        summary += f" Refund status is {matched_txn.refund_status}."
    if verdict == EvidenceVerdict.INCONSISTENT:
        return f"{summary} The available records do not support the reported {topic}."
    if case_type == CaseType.DUPLICATE_PAYMENT:
        return (
            f"{summary} A second successful payment within 24 hours suggests a possible duplicate."
        )
    return summary


def generate_recommended_next_action(
    case_type: CaseType,
    matched_txn: Transaction | None,
    verdict: EvidenceVerdict,
) -> str:
    """Generate the next recommended operational task for the support agent.

    Args:
        case_type: The classified CaseType.
        matched_txn: The matched Transaction or None.
        verdict: The EvidenceVerdict.

    Returns:
        str: Recommended next action text.
    """
    if verdict == EvidenceVerdict.INSUFFICIENT_DATA:
        return "Verify account profile details and request additional transaction details or receipts from the customer."

    if verdict == EvidenceVerdict.INCONSISTENT:
        return "Review the discrepancy against the original payment and any subsequent adjustments."

    if case_type == CaseType.PAYMENT_FAILED:
        return "Verify payment ledger details and check payment processor logs to check auto-reversal status."

    if case_type == CaseType.WRONG_TRANSFER:
        return "Verify beneficiary details and initiate recall dispute workflow with the recipient's bank."

    if case_type == CaseType.DUPLICATE_PAYMENT:
        return "Review duplicate transaction history logs and escalate to Payments Operations to authorize adjustment."

    if case_type == CaseType.REFUND_REQUEST:
        return "Explain merchant refund cycles to the customer and guide them through the merchant dispute process."

    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        return "Escalate immediately to Fraud Risk, log security incident details, and advise customer to update credentials."

    if case_type == CaseType.MERCHANT_SETTLEMENT_DELAY:
        return "Contact Merchant Operations to check settlement batch queues and clearing networks."

    if case_type == CaseType.AGENT_CASH_IN_ISSUE:
        return "Verify agent ledger balance records and coordinate with Agent Network Operations."

    return "Follow standard operational procedures to review transaction history details."


def generate_customer_reply(
    case_type: CaseType,
    matched_txn: Transaction | None,
    verdict: EvidenceVerdict,
) -> str:
    """Generate a polite, empathetic support reply for the customer.

    Args:
        case_type: The classified CaseType.
        matched_txn: The matched Transaction or None.
        verdict: The EvidenceVerdict.

    Returns:
        str: Empathy-driven customer reply.
    """
    # 1. Empathetic Opening Rotations based on Case Type
    openings = {
        CaseType.WRONG_TRANSFER: "Thank you for reporting this transfer issue. We understand your concern about mistaken funds.",
        CaseType.PAYMENT_FAILED: "We understand your concern regarding the failed payment. We appreciate you bringing this to our attention.",
        CaseType.DUPLICATE_PAYMENT: "Thank you for bringing this duplicate billing concern to our attention. We understand duplicate charges are frustrating.",
        CaseType.REFUND_REQUEST: "We appreciate you reaching out about this refund request. We are here to help guide you through the process.",
        CaseType.PHISHING_OR_SOCIAL_ENGINEERING: "We appreciate you bringing this security concern to our attention immediately. Protecting your account is our top priority.",
        CaseType.MERCHANT_SETTLEMENT_DELAY: "We understand your concern regarding the pending merchant settlement. Thank you for reporting this delay.",
        CaseType.AGENT_CASH_IN_ISSUE: "Thank you for reporting this agent deposit issue. We understand the importance of correcting your cash-in balance.",
        CaseType.OTHER: "Thank you for reaching out to customer support. We appreciate you bringing this matter to our attention.",
    }
    open_txt = openings.get(case_type, openings[CaseType.OTHER])

    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        return f"{open_txt} Please contact the security team through official support channels immediately."
    if verdict == EvidenceVerdict.INSUFFICIENT_DATA:
        return f"{open_txt} To help us review this, please provide the payment reference and date through official support channels."
    if verdict == EvidenceVerdict.INCONSISTENT:
        return f"{open_txt} Your report needs further review because the available details differ."
    return f"{open_txt} We need to review the payment records before we can confirm the outcome."
