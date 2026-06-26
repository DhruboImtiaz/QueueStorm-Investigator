"""Module containing reusable templates for agent summaries, recommendations, and customer replies."""

from typing import Optional
from models.request_models import Transaction
from models.response_models import CaseType, EvidenceVerdict


def generate_agent_summary(
    case_type: CaseType,
    matched_txn: Optional[Transaction],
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
    case_desc = case_type.value.replace("_", " ")

    if verdict == EvidenceVerdict.INSUFFICIENT_DATA:
        return (
            f"The customer reported a {case_desc} concern, but no matching record was found in the history. "
            f"Limited supporting evidence is available in the transaction logs."
        )

    # Context variables
    tx_id = matched_txn.transaction_id if matched_txn else ""
    amount = f"{matched_txn.amount:.2f}" if matched_txn else ""
    c_party = matched_txn.counterparty if matched_txn else ""

    if verdict == EvidenceVerdict.INCONSISTENT:
        return (
            f"The customer reported a {case_desc} regarding transaction {tx_id} of amount {amount}, "
            f"but logs indicate contradictory evidence. Limited supporting evidence supports this claim."
        )

    # Consistent verdict cases
    if case_type == CaseType.PAYMENT_FAILED:
        return (
            f"A failed payment of {amount} to {c_party} was successfully matched (Txn: {tx_id}). "
            f"System logs confirm the failure status, showing strong transaction alignment."
        )

    if case_type == CaseType.WRONG_TRANSFER:
        return (
            f"A mistaken transfer of {amount} to recipient {c_party} was matched (Txn: {tx_id}). "
            f"The transaction details match the customer's claims, showing strong transaction alignment."
        )

    if case_type == CaseType.DUPLICATE_PAYMENT:
        return (
            f"A duplicate charge of {amount} to {c_party} was verified (Txn: {tx_id}). "
            f"Multiple identical charges appear within a short window, showing strong transaction alignment."
        )

    if case_type == CaseType.REFUND_REQUEST:
        return (
            f"A refund request was submitted for a successful payment of {amount} to {c_party} (Txn: {tx_id}). "
            f"The transaction is eligible, showing strong transaction alignment."
        )

    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        tx_detail = f" associated with transaction {tx_id}" if tx_id else ""
        return (
            f"A potential phishing or social engineering threat was reported{tx_detail}. "
            f"Security keywords were identified, indicating a high-risk security threat."
        )

    if case_type == CaseType.MERCHANT_SETTLEMENT_DELAY:
        return (
            f"A merchant settlement delay was reported for Txn {tx_id} of {amount} to {c_party}. "
            f"The transaction is successfully captured but pending settlement, showing strong alignment."
        )

    if case_type == CaseType.AGENT_CASH_IN_ISSUE:
        return (
            f"An agent cash-in issue of {amount} was reported (Txn: {tx_id}). "
            f"The deposit logs match the customer's claim details, showing strong transaction alignment."
        )

    return (
        f"A general inquiry was resolved for transaction {tx_id} of amount {amount}. "
        f"The transaction is consistent with support logs, showing strong transaction alignment."
    )


def generate_recommended_next_action(
    case_type: CaseType,
    matched_txn: Optional[Transaction],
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
        return "Perform a manual history review and check audit logs for account anomalies. Freeze credentials if fraud is suspected."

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
    matched_txn: Optional[Transaction],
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

    # 2. Verdict Handling
    if verdict == EvidenceVerdict.INSUFFICIENT_DATA:
        return (
            f"{open_txt} We checked your recent history but could not locate a matching transaction. "
            f"An official support representative will contact you through our secure inbox to collect a receipt or reference details."
        )

    # Context values
    tx_id = matched_txn.transaction_id if matched_txn else ""
    amount = f"{matched_txn.amount:.2f}" if matched_txn else ""
    c_party = matched_txn.counterparty if matched_txn else ""

    if verdict == EvidenceVerdict.INCONSISTENT:
        return (
            f"{open_txt} We reviewed transaction {tx_id} of amount {amount}, but found a discrepancy "
            f"compared to your report. An official support specialist will review your case and contact you shortly."
        )

    # Consistent verdict cases
    if case_type == CaseType.PAYMENT_FAILED:
        return (
            f"{open_txt} We confirmed that your payment of {amount} to {c_party} (Txn: {tx_id}) failed. "
            f"Our team is checking the settlement status, and we will update you via secure in-app message on pending credits."
        )

    if case_type == CaseType.WRONG_TRANSFER:
        return (
            f"{open_txt} We have logged your request regarding the transfer of {amount} to {c_party} (Txn: {tx_id}). "
            f"We are initiating the recovery verification process and will contact you via official support channels with updates."
        )

    if case_type == CaseType.DUPLICATE_PAYMENT:
        return (
            f"{open_txt} We detected a potential duplicate charge of {amount} to {c_party} (Txn: {tx_id}). "
            f"Our payments team is verifying the ledger, and we will message you through our authorized channels once confirmed."
        )

    if case_type == CaseType.REFUND_REQUEST:
        return (
            f"{open_txt} We received your refund request for your payment of {amount} to {c_party} (Txn: {tx_id}). "
            f"We are coordinating the details with the merchant team, and we will update you on the progress via our secure inbox."
        )

    if case_type == CaseType.PHISHING_OR_SOCIAL_ENGINEERING:
        tx_ref = f" regarding transaction {tx_id}" if tx_id else ""
        return (
            f"{open_txt} We have placed a temporary protective hold on your account{tx_ref}. "
            f"An official security representative will reach out through our secure channel to guide you through updating credentials."
        )

    if case_type == CaseType.MERCHANT_SETTLEMENT_DELAY:
        return (
            f"{open_txt} We are checking the settlement delay for transaction {tx_id} of amount {amount}. "
            f"Our merchant operations team is working to clear this batch, and we will keep you updated through our app inbox."
        )

    if case_type == CaseType.AGENT_CASH_IN_ISSUE:
        return (
            f"{open_txt} We are verifying your cash-in transaction of {amount} at the agent counter (Txn: {tx_id}). "
            f"We will coordinate with the agent network and reach out via our authorized support chat with details."
        )

    return (
        f"{open_txt} We matched your report to transaction {tx_id} of amount {amount}. "
        f"A customer service specialist is reviewing the case details and will contact you soon."
    )
