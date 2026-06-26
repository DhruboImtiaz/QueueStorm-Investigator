"""Module defining request schemas for the ticket analysis API."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class Transaction(BaseModel):
    """Pydantic model representing a customer's transaction details."""

    transaction_id: str = Field(
        ..., description="Unique identifier for the transaction."
    )
    timestamp: str = Field(
        ..., description="ISO 8601 formatted timestamp of the transaction."
    )
    type: str = Field(
        ..., description="Type of transaction (e.g., transfer, cash_in, cash_out)."
    )
    amount: float = Field(
        ..., description="Amount involved in the transaction."
    )
    counterparty: str = Field(
        ..., description="Counterparty name or identifier."
    )
    status: str = Field(
        ..., description="Status of the transaction (e.g., success, pending, failed)."
    )


class TicketAnalyzeRequest(BaseModel):
    """Pydantic model for incoming ticket analysis requests."""

    ticket_id: str = Field(
        ..., description="Unique identifier for the ticket."
    )
    complaint: str = Field(
        ..., description="Detailed text content describing the customer complaint."
    )
    language: Optional[str] = Field(
        None, description="Optional language of the complaint."
    )
    channel: Optional[str] = Field(
        None, description="Optional communication channel where the ticket was received."
    )
    user_type: Optional[str] = Field(
        None, description="Optional tier or type of the user (e.g., retail, merchant)."
    )
    campaign_context: Optional[str] = Field(
        None, description="Optional metadata concerning promotion/campaign context."
    )
    transaction_history: Optional[List[Transaction]] = Field(
        None, description="Optional list of transactions related to the customer."
    )
    metadata: Optional[Dict[str, Any]] = Field(
        None, description="Optional unstructured metadata dictionary."
    )
