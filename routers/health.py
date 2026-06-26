"""Router module for health check endpoints."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/health", summary="Perform a system health check")
def health_check() -> dict[str, str]:
    """Perform a health check to ensure the service is running and accessible.

    Returns:
        A dictionary containing the status of the service.
    """
    return {"status": "ok"}
