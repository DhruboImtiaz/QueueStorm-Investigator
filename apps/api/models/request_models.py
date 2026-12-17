"""Module defining request schemas for the ticket analysis API."""

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


class Transaction(BaseModel):
    """Pydantic model representing a customer's transaction details."""

    settlement_status: str | None = None
    refund_status: str | None = None
    order_id: str | None = None
    gateway: str | None = None
    payment_reference: str | None = None
    transaction_id: str = Field(..., description="Unique identifier for the transaction.")
    timestamp: str = Field(..., description="ISO 8601 formatted timestamp of the transaction.")
    type: str = Field(..., description="Type of transaction (e.g., transfer, cash_in, cash_out).")
    amount: Decimal = Field(
        ..., max_digits=18, decimal_places=2, description="Amount involved in the transaction."
    )
    counterparty: str = Field(..., description="Counterparty name or identifier.")
    status: str = Field(
        ..., description="Status of the transaction (e.g., success, pending, failed)."
    )


class TicketAnalyzeRequest(BaseModel):
    """Pydantic model for incoming ticket analysis requests."""

    ticket_id: str = Field(..., description="Unique identifier for the ticket.")
    complaint: str = Field(
        ..., description="Detailed text content describing the customer complaint."
    )
    language: str | None = Field(None, description="Optional language of the complaint.")
    channel: str | None = Field(
        None, description="Optional communication channel where the ticket was received."
    )
    user_type: str | None = Field(
        None, description="Optional tier or type of the user (e.g., retail, merchant)."
    )
    campaign_context: str | None = Field(
        None, description="Optional metadata concerning promotion/campaign context."
    )
    transaction_history: list[Transaction] | None = Field(
        None, description="Optional list of transactions related to the customer."
    )
    metadata: dict[str, Any] | None = Field(
        None, description="Optional unstructured metadata dictionary."
    )
