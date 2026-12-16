"""Module providing safety validation and sanitization for customer-facing messages."""

import re


def sanitize_customer_reply(reply: str) -> str:
    """Validate and sanitize the customer reply to prevent policy violations.

    Ensures the response never asks for OTP/PIN/passwords/card details,
    never promises absolute refunds/reversals/recovery/unblocking, and
    never points to unofficial contacts. Replaces breaches with safe phrasing.

    Args:
        reply: The raw template customer reply.

    Returns:
        str: The sanitized customer reply.
    """
    reply_lower = reply.lower()

    # 1. Block requesting sensitive security credentials
    credentials_pattern = r"\b(ask|provide|send|give|share|input|enter|tell|write)\b.*\b(otp|pin|password|card\s*number|cvv|credentials)\b"
    if re.search(credentials_pattern, reply_lower) or any(
        kw in reply_lower for kw in ["your otp", "your pin", "your password", "your card number"]
    ):
        return (
            "For security reasons, we will never ask for your PIN, OTP, password, "
            "or card details. Please do not share them with anyone."
        )

    # 2. Block direct promises of refunds/reversals
    # Replace absolute promises with conditional phrases
    refund_promise_pattern = (
        r"\b(promise|guarantee|will)\b.*\b(refund|reverse|reversal|credit\s*back)\b"
    )
    if re.search(refund_promise_pattern, reply_lower) or any(
        kw in reply_lower for kw in ["will be refunded", "will refund", "refund you", "will credit"]
    ):
        # Substitute absolute statements with standard review phrasing
        return (
            "We have logged your request and are reviewing the transaction status. "
            "We will update you on the resolution within 2-3 business days."
        )

    # 3. Block absolute promises of account recovery/unblocking
    recovery_promise_pattern = r"\b(will|promise|guarantee)\b.*\b(unblock|recover|unlock|restore)\b"
    if re.search(recovery_promise_pattern, reply_lower) or any(
        kw in reply_lower
        for kw in ["will recover", "will unblock", "will unlock", "account is unblocked"]
    ):
        return (
            "We are currently reviewing your account status and security details. "
            "Our support team will contact you once the verification process is complete."
        )

    # 4. Block directing to unofficial third-party contacts
    third_party_pattern = r"\b(whatsapp|telegram|signal|skype|viber|facebook|twitter|instagram|line|link|click here)\b"
    if re.search(third_party_pattern, reply_lower):
        return (
            "Please use only the official support channels inside our application "
            "or contact us directly at support@queuestorm.com."
        )

    return reply
