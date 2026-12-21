"""Main application entry point for the QueueStorm Investigator API."""

import logging
import os
from json import JSONDecodeError

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from routers import (
    analyze,
    health,
    imports,
    investigations,
    payments,
    portal,
    reconciliations,
    workspaces,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("queuestorm-api")

app = FastAPI(
    title="QueueStorm Investigator API",
    description="Rule-based ticket investigation API for fintech validation and routing.",
    version="1.0.0",
)

# Register routers
app.include_router(portal.router, tags=["Customer portal and evidence"])
app.include_router(workspaces.router, tags=["Workspaces"])
app.include_router(imports.router, tags=["Payment imports"])
app.include_router(reconciliations.router, tags=["Reconciliation"])
app.include_router(payments.router, tags=["Payments"])
app.include_router(health.router, tags=["Health"])
app.include_router(investigations.router, tags=["Investigation"])
if os.getenv("ENV", "development") == "development":
    app.include_router(analyze.router, tags=["Legacy sandbox"])


@app.get("/", include_in_schema=False)
async def root_redirect() -> RedirectResponse:
    """Redirect root path to the API documentation."""
    return RedirectResponse(url="/docs")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Handle request validation errors (e.g., missing fields, type mismatches).

    Args:
        request: The incoming HTTP request.
        exc: The validation exception.

    Returns:
        JSONResponse: A sanitized 422 response with error details.
    """
    logger.warning("Validation error on request %s", request.url.path)

    # Format a user-friendly error summary
    error_details = []
    for error in exc.errors():
        # Check if the error is due to invalid/malformed JSON
        err_type = error.get("type", "")
        err_msg = error.get("msg", "").lower()
        if err_type == "json_invalid" or "json decode" in err_msg or "json" in err_type:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "error": "Bad Request",
                    "message": "Invalid JSON format in request body.",
                },
            )

        loc = " -> ".join(str(item) for item in error.get("loc", []))
        msg = error.get("msg", "Invalid value")
        error_details.append({"field": loc, "message": msg})

    return JSONResponse(
        status_code=422,
        content={
            "error": "Validation Error",
            "message": "The request payload failed validation.",
            "details": error_details,
        },
    )


@app.exception_handler(JSONDecodeError)
async def json_decode_exception_handler(request: Request, exc: JSONDecodeError) -> JSONResponse:
    """Handle invalid JSON payloads.

    Args:
        request: The incoming HTTP request.
        exc: The JSON decode exception.

    Returns:
        JSONResponse: A sanitized 400 response.
    """
    logger.warning("JSON decode failure on request %s: %s", request.url.path, str(exc))
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": "Bad Request",
            "message": "Invalid JSON format in request body.",
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Global catch-all exception handler to prevent stack trace leaks.

    Args:
        request: The incoming HTTP request.
        exc: The unhandled exception.

    Returns:
        JSONResponse: A clean 500 response without internal details.
    """
    # Log the full exception internally for debugging
    logger.exception("Unhandled exception occurred during request to %s:", request.url.path)

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal Server Error",
            "message": "An unexpected error occurred. Please contact support.",
        },
    )
