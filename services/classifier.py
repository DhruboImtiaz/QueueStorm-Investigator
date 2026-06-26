"""Module for keyword-based ticket classification with Bangla and Banglish support."""

from models.response_models import CaseType


def classify_case(complaint: str) -> CaseType:
    """Classify the complaint into a specific CaseType based on keyword matching rules.

    Supports English, Bangla, and Banglish text expressions.

    Args:
        complaint: The customer's complaint text.

    Returns:
        CaseType: The classified category of the case.
    """
    if not complaint or not complaint.strip():
        return CaseType.OTHER

    complaint_lower = complaint.lower()

    # 1. Phishing or Social Engineering (Highest risk priority)
    phishing_keywords = [
        "otp",
        "pin",
        "password",
        "scam",
        "call pretending",
        "fraud",
        "hacked",
        "social engineering",
        "stolen",
        "compromised",
        "kod",
        "code share",
        "pin share",
        "otp share",
        "churi",
        "protarona",
        "hack hoyeche",
        "কোড",
        "প্রতারণা",
        "হ্যাক",
    ]
    if any(keyword in complaint_lower for keyword in phishing_keywords):
        return CaseType.PHISHING_OR_SOCIAL_ENGINEERING

    # 2. Wrong Transfer
    wrong_transfer_keywords = [
        "wrong transfer",
        "wrong number",
        "mistaken transfer",
        "wrong recipient",
        "sent to wrong",
        "accidental transfer",
        "sent by mistake",
        "accidentally sent",
        "accidentally send",
        "mistakenly sent",
        "mistakenly send",
        "wrong person",
        "vul transfer",
        "bhul transfer",
        "vul number",
        "bhul number",
        "vul recipient",
        "bhul recipient",
        "vul manush",
        "bhul manush",
        "vul kothao",
        "bhul kothao",
        "vul send",
        "bhul send",
        "bhul number",
        "ভুল",
        "ভুল নাম্বার",
        "ভুল ট্রান্সফার",
    ]
    if any(keyword in complaint_lower for keyword in wrong_transfer_keywords):
        return CaseType.WRONG_TRANSFER

    # 3. Duplicate Payment
    duplicate_keywords = [
        "duplicate",
        "twice",
        "double payment",
        "charged twice",
        "paid twice",
        "repeated transfer",
        "dui bar",
        "double charge",
        "twice charge",
        "2 bar",
        "দুইবার",
        "ডাবল চার্জ",
        "ডাবল পেমেন্ট",
    ]
    if any(keyword in complaint_lower for keyword in duplicate_keywords):
        return CaseType.DUPLICATE_PAYMENT

    # 4. Refund Request
    refund_keywords = [
        "refund",
        "chargeback",
        "reimburse",
        "return money",
        "get money back",
        "taka ferot",
        "ferot chai",
        "money back",
        "refund chai",
        "ফেরত",
        "টাকা ফেরত",
        "রিফান্ড",
    ]
    if any(keyword in complaint_lower for keyword in refund_keywords):
        return CaseType.REFUND_REQUEST

    # 5. Merchant Settlement Delay
    merchant_keywords = [
        "merchant settlement",
        "settlement delay",
        "not settled",
        "merchant payout",
        "settle my account",
        "settlement hoyni",
        "merchant settlement delay",
        "settlement atka",
        "মার্চেন্ট সেটেলমেন্ট",
        "সেটেলমেন্ট",
    ]
    if any(keyword in complaint_lower for keyword in merchant_keywords):
        return CaseType.MERCHANT_SETTLEMENT_DELAY

    # 6. Agent Cash In Issue
    agent_keywords = [
        "agent cash in",
        "agent cash-in",
        "cash-in failed",
        "agent deposit",
        "deposit via agent",
        "agent cash in hoyni",
        "agent cashin failed",
        "এজেন্ট ক্যাশ ইন",
        "ক্যাশ ইন",
    ]
    if any(keyword in complaint_lower for keyword in agent_keywords):
        return CaseType.AGENT_CASH_IN_ISSUE

    # 7. Payment Failed
    failed_keywords = [
        "failed",
        "fail",
        "deducted",
        "declined",
        "decline",
        "rejected",
        "reject",
        "error",
        "did not go through",
        "didn't go through",
        "payment failure",
        "balance kete",
        "taka kete",
        "kete nilo",
        "kete niche",
        "payment hoy nai",
        "payment hoyni",
        "taka keteche",
        "failed hoyeche",
        "fail korse",
        "টাকা কেটে",
        "টাকা কেটেছে",
        "পেমেন্ট হয় নাই",
        "পেমেন্ট হয়নি",
        "ব্যালেন্স কেটেছে",
        "ব্যালেন্স কেটে",
    ]
    if any(keyword in complaint_lower for keyword in failed_keywords):
        return CaseType.PAYMENT_FAILED

    # Fallback default
    return CaseType.OTHER
