"""Router module for ticket analysis and investigation endpoints."""

from fastapi import APIRouter
from models.request_models import TicketAnalyzeRequest
from models.response_models import TicketAnalyzeResponse
from services import investigation

router = APIRouter()


@router.post(
    "/analyze-ticket",
    response_model=TicketAnalyzeResponse,
    summary="Analyze a ticket complaint and perform transaction investigation",
)
def analyze_ticket_endpoint(
    request: TicketAnalyzeRequest,
) -> TicketAnalyzeResponse:
    """Analyze the given ticket and related transaction history.

    This endpoint validates the request payload and calls the investigation service
    to generate validation and routing outcomes.

    Args:
        request: The TicketAnalyzeRequest payload.

    Returns:
        TicketAnalyzeResponse: The investigation and routing outcomes.
    """
    response = investigation.analyze_ticket(request)
    return response
