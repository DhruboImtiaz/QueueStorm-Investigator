"""Module defining response schemas and related enums for the ticket analysis API."""

from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class EvidenceVerdict(str, Enum):
    """Enumeration representing the outcome of transaction/evidence validation."""

    CONSISTENT = "consistent"
    INCONSISTENT = "inconsistent"
    INSUFFICIENT_DATA = "insufficient_data"


class Severity(str, Enum):
    """Enumeration representing the urgency or severity of the ticket."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Department(str, Enum):
    """Enumeration representing the company department responsible for resolution."""

    CUSTOMER_SUPPORT = "customer_support"
    DISPUTE_RESOLUTION = "dispute_resolution"
    PAYMENTS_OPS = "payments_ops"
    MERCHANT_OPERATIONS = "merchant_operations"
    AGENT_OPERATIONS = "agent_operations"
    FRAUD_RISK = "fraud_risk"


class CaseType(str, Enum):
    """Enumeration representing the identified type/category of the issue."""

    WRONG_TRANSFER = "wrong_transfer"
    PAYMENT_FAILED = "payment_failed"
    REFUND_REQUEST = "refund_request"
    DUPLICATE_PAYMENT = "duplicate_payment"
    MERCHANT_SETTLEMENT_DELAY = "merchant_settlement_delay"
    AGENT_CASH_IN_ISSUE = "agent_cash_in_issue"
    PHISHING_OR_SOCIAL_ENGINEERING = "phishing_or_social_engineering"
    OTHER = "other"


class TicketAnalyzeResponse(BaseModel):
    """Pydantic model representing the response of a ticket analysis."""

    ticket_id: str = Field(
        ..., description="Unique identifier for the ticket being analyzed."
    )
    relevant_transaction_id: Optional[str] = Field(
        None, description="Identifier of the transaction related to the issue, if any."
    )
    evidence_verdict: EvidenceVerdict = Field(
        ..., description="Verdict on how well the evidence aligns with the customer's claims."
    )
    case_type: CaseType = Field(
        ..., description="Classification category for the ticket."
    )
    severity: Severity = Field(
        ..., description="Calculated urgency/severity of the issue."
    )
    department: Department = Field(
        ..., description="The team/department that should handle the ticket."
    )
    agent_summary: str = Field(
        ..., description="A concise explanation/summary of the issue for the agent."
    )
    recommended_next_action: str = Field(
        ..., description="The recommended next action the agent should perform."
    )
    customer_reply: str = Field(
        ..., description="Draft response message that can be sent to the customer."
    )
    human_review_required: bool = Field(
        ..., description="Flag indicating if a human agent must review the ticket manually."
    )
    confidence: float = Field(
        ..., description="Confidence score of the automated investigation (between 0.0 and 1.0)."
    )
    reason_codes: List[str] = Field(
        ..., description="List of reason/logic codes explaining the classification and verdict."
    )
