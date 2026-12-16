"""Utility helper functions for the ticket investigation API.

This module is reserved for future utility functions, such as date parsing,
string manipulation, logging formatters, or sanitization helpers.
"""


def format_iso_timestamp(timestamp_str: str) -> str:
    """Format or parse raw timestamps if needed by subsequent features.

    Args:
        timestamp_str: The raw ISO timestamp string.

    Returns:
        str: Formatted or validated timestamp string.
    """
    # TODO: Implement timestamp validation/parsing helper in future tasks
    return timestamp_str


def sanitize_complaint_text(text: str) -> str:
    """Sanitize the input complaint text.

    Args:
        text: Raw complaint text from user.

    Returns:
        str: Sanitized text.
    """
    # TODO: Implement text normalization, stripping or sanitization when integration starts
    return text.strip()
