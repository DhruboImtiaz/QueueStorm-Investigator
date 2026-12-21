"""Parse a single customer's synthetic payment export without storing the source file."""

import csv
import io
import re
from datetime import UTC, datetime
from decimal import Decimal

REQUIRED = (
    "transaction_id",
    "payment_reference",
    "gateway",
    "occurred_at",
    "amount",
    "currency",
    "counterparty",
    "status",
)
OPTIONAL = ("order_id", "kind", "settlement_status", "refund_status")
OPTIONS = {
    "kind": ("payment", "merchant_payment", "transfer", "cash_in", "cash_out", "refund"),
    "status": ("success", "pending", "failed", "declined", "completed", "reversed", "refunded"),
    "settlement_status": ("settled", "pending", "failed", "not_applicable"),
    "refund_status": ("none", "pending", "completed", "failed", "partial", "refunded"),
}
MAX_BYTES = 1024 * 1024


def read_csv(content, label="payment"):
    if len(content.encode("utf-8")) > MAX_BYTES or "\x00" in content or "\ufffd" in content:
        raise ValueError("Use a UTF-8 CSV of at most 1 MiB without null bytes.")
    reader = csv.reader(io.StringIO(content.removeprefix("\ufeff"), newline=""), strict=True)
    try:
        headers = [s.strip() for s in next(reader, [])]
        if not 1 <= len(headers) <= 40 or any(
            not h or len(h) > 100 or not h.isprintable() for h in headers
        ):
            raise ValueError("Use 1–40 nonempty column names of up to 100 characters.")
        if len({h.casefold() for h in headers}) != len(headers):
            raise ValueError("Column names must be unique.")
        records = []
        for row in reader:
            if not row:
                continue
            if len(records) >= 1000:
                raise ValueError(f"Split this file into batches of up to 1,000 {label}s.")
            records.append((reader.line_num, row))
    except csv.Error as exc:
        raise ValueError(
            f"Malformed CSV near line {reader.line_num}. Check quotes and field lengths."
        ) from exc
    if not records:
        raise ValueError(f"The CSV needs a header and at least one {label}.")
    return headers, records


def columns(headers):
    return {
        "headers": headers,
        "required": REQUIRED,
        "optional": OPTIONAL,
        "mapping": {h.lower(): h for h in headers if h.lower() in REQUIRED + OPTIONAL},
    }


def normalize(values):
    missing = [field for field in REQUIRED if not values.get(field)]
    if missing:
        raise ValueError("Missing " + ", ".join(missing))
    if any(len(v) > 120 or not v.isprintable() for v in values.values() if v):
        raise ValueError("Fields must contain at most 120 printable characters.")
    for field in ("transaction_id", "order_id", "payment_reference"):
        if values.get(field) and not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}", values[field]
        ):
            raise ValueError(
                f"Invalid {field}. Use letters, digits, dots, colons, slashes, underscores or hyphens."
            )
    if values["currency"].upper() != "BDT":
        raise ValueError("Currency must be BDT.")
    amount = values["amount"]
    if not re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,2})?", amount) or Decimal(amount) <= 0:
        raise ValueError("Use a positive amount with up to two decimal places.")
    try:
        at = datetime.fromisoformat(values["occurred_at"])
        if at.utcoffset() is None:
            raise ValueError
        timestamp = at.astimezone(UTC).isoformat()
    except (ValueError, OverflowError) as exc:
        raise ValueError(
            "Use an ISO timestamp with a time zone, e.g. 2026-12-01T10:00:00+06:00."
        ) from exc
    result = {
        "transaction_id": values["transaction_id"],
        "order_id": values.get("order_id") or None,
        "gateway": values["gateway"].lower(),
        "payment_reference": values["payment_reference"],
        "amount_minor": int(Decimal(amount) * 100),
        "currency": "BDT",
        "occurred_at": timestamp,
        "counterparty": values["counterparty"],
    }
    for field, allowed in OPTIONS.items():
        value = (values.get(field) or ("payment" if field == "kind" else "")).lower()
        if value and value not in allowed:
            raise ValueError(f"Invalid {field}. Choose from " + ", ".join(allowed))
        result[field] = value or None
    return result


def parse(content, mapping, customer_id):
    headers, records = read_csv(content)
    if set(mapping) - set(REQUIRED + OPTIONAL) or not set(REQUIRED) <= set(mapping):
        raise ValueError("Map all required fields.")
    if set(mapping.values()) - set(headers) or len(set(mapping.values())) != len(mapping):
        raise ValueError("Choose a different CSV column for each field.")
    identity = next((h for h in headers if h.lower() == "customer_id"), None)
    if identity in mapping.values():
        raise ValueError("The customer_id column is reserved for customer checks.")
    valid = []
    errors = []
    for number, row in records:
        try:
            if len(row) != len(headers):
                raise ValueError("The number of fields differs from the header.")
            raw = dict(zip(headers, row))
            if identity and raw[identity].strip() != customer_id:
                raise ValueError("The CSV customer_id does not match the selected customer.")
            valid.append(
                (number, normalize({field: raw[h].strip() for field, h in mapping.items()}))
            )
        except ValueError as exc:
            errors.append({"line": number, "message": str(exc)})
    return valid, errors


def classify(valid, existing, customer_id, errors):
    by_id = {}
    by_reference = {}

    def remember(customer, payment):
        by_id[payment["transaction_id"]] = (customer, payment)
        by_reference[payment["gateway"], payment["payment_reference"]] = (customer, payment)

    for stored in existing:
        remember(stored.pop("customer_id"), stored)
    new = []
    skipped = []
    for number, payment in valid:
        prior = by_id.get(payment["transaction_id"]) or by_reference.get(
            (payment["gateway"], payment["payment_reference"])
        )
        if prior is None:
            remember(customer_id, payment)
            new.append(payment)
        elif prior == (customer_id, payment):
            skipped.append(number)
        else:
            errors.append(
                {
                    "line": number,
                    "message": "Transaction ID or gateway reference conflicts with a different payment or customer.",
                }
            )
    errors.sort(key=lambda e: e["line"])
    return new, skipped
