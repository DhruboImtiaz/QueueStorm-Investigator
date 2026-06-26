"""Service layer module orchestrating the ticket investigation engine with structured logging."""

import logging
from models.request_models import TicketAnalyzeRequest
from models.response_models import TicketAnalyzeResponse
from services import classifier, evidence, matcher, routing

logger = logging.getLogger("investigation-engine")


def analyze_ticket(request: TicketAnalyzeRequest) -> TicketAnalyzeResponse:
    """Orchestrate the deterministic rule-based investigation process.

    This coordinator executes the matching, classification, evidence evaluation,
    and routing sub-modules to formulate the complete TicketAnalyzeResponse payload.
    Major pipeline stages are safely logged without leaking sensitive customer details.

    Args:
        request: The TicketAnalyzeRequest payload containing complaint and history logs.

    Returns:
        TicketAnalyzeResponse: The calculated validation outcome.
    """
    ticket_id = request.ticket_id
    complaint_text = request.complaint if request.complaint else ""
    history_list = request.transaction_history if request.transaction_history is not None else []

    logger.info(
        "Stage 1: Ticket analysis started. Ticket ID: %s. "
        "Complaint text length: %d. History records count: %d.",
        ticket_id,
        len(complaint_text),
        len(history_list),
    )

    # 1. Match the best transaction from history
    matched_txn = matcher.find_best_transaction(complaint_text, history_list)
    logger.info(
        "Stage 2: Transaction matching complete. Ticket ID: %s. "
        "Matched ID: %s.",
        ticket_id,
        matched_txn.transaction_id if matched_txn else "None",
    )

    # 2. Classify the case type based on complaint keywords (supports Bangla/Banglish)
    case_type = classifier.classify_case(complaint_text)
    logger.info(
        "Stage 3: Case classification complete. Ticket ID: %s. "
        "Classified Case Type: %s.",
        ticket_id,
        case_type.value,
    )

    # 3. Parse complaint details and validate evidence consistency/patterns
    parsed_complaint = matcher.parse_complaint(complaint_text)
    verdict, confidence, reason_codes = evidence.evaluate_evidence(
        parsed_complaint, matched_txn, history_list, case_type
    )
    logger.info(
        "Stage 4: Evidence evaluation complete. Ticket ID: %s. "
        "Evidence Verdict: %s. Confidence: %.4f. Reason Codes: %s.",
        ticket_id,
        verdict.value,
        confidence,
        ", ".join(reason_codes),
    )

    # 4. Routing, Severity, and human review determination
    department = routing.determine_department(case_type)
    severity = routing.determine_severity(case_type, matched_txn)
    human_review_required = routing.requires_human_review(
        case_type, matched_txn, verdict, confidence
    )
    logger.info(
        "Stage 5: Routing determined. Ticket ID: %s. "
        "Routed Department: %s. Severity: %s. Human Review Required: %s.",
        ticket_id,
        department.value,
        severity.value,
        str(human_review_required),
    )

    # 5. Generate dynamic summary and support copy messages (via safety sanitization)
    agent_summary, next_action, customer_reply = routing.generate_response_messages(
        case_type, matched_txn, verdict
    )

    relevant_txn_id = matched_txn.transaction_id if matched_txn else None

    return TicketAnalyzeResponse(
        ticket_id=ticket_id,
        relevant_transaction_id=relevant_txn_id,
        evidence_verdict=verdict,
        case_type=case_type,
        severity=severity,
        department=department,
        agent_summary=agent_summary,
        recommended_next_action=next_action,
        customer_reply=customer_reply,
        human_review_required=human_review_required,
        confidence=confidence,
        reason_codes=reason_codes,
    )
