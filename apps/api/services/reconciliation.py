"""Compare synthetic BDT exports using integer poisha, preserving uncertain matches."""

import re
from collections import Counter, defaultdict
from datetime import UTC, datetime
from decimal import Decimal

from services.payment_csv import OPTIONS, read_csv

FIELDS = {
    "orders": ("order_id", "customer_id", "amount", "status", "occurred_at"),
    "payments": ("transaction_id", "gateway", "amount", "status", "occurred_at"),
    "settlements": ("transaction_id", "amount", "status"),
}
STATES = {
    "orders": ("paid", "confirmed", "pending", "cancelled", "refunded"),
    "payments": OPTIONS["status"],
    "settlements": ("pending", "failed", "settled"),
}
PAID = ("paid", "confirmed")


def parse(kind, raw):
    headers, rows = read_csv(raw, kind[:-1])
    headers = [name.lower() for name in headers]
    if missing := set(FIELDS[kind]) - set(headers):
        raise ValueError("Missing columns: " + ", ".join(sorted(missing)))
    seen = set()
    records = []
    for line, fields in rows:
        values = dict(zip(headers, (f.strip() for f in fields), strict=False))
        if len(fields) != len(headers) or not all(values[k] for k in FIELDS[kind]):
            raise ValueError(f"Line {line}: check column count and required fields.")
        primary = values[FIELDS[kind][0]]
        if primary in seen:
            raise ValueError(f"Line {line}: repeated {FIELDS[kind][0]}.")
        seen.add(primary)
        row = {}
        for field in ("transaction_id", "order_id", "customer_id", "payment_reference"):
            value = values.get(field, "")
            if value and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,99}", value):
                raise ValueError(f"Line {line}: invalid {field}.")
            row[field] = value
        for field, choices in (
            ("status", STATES[kind]),
            ("refund_status", OPTIONS["refund_status"]),
            ("settlement_status", OPTIONS["settlement_status"]),
        ):
            value = values.get(field, "").lower()
            if value and value not in choices:
                raise ValueError(f"Line {line}: expected {field} from {', '.join(choices)}.")
            row[field] = value
        if kind == "payments":
            gateway = values["gateway"]
            if not gateway.isprintable() or len(gateway) > 60:
                raise ValueError(f"Line {line}: use a gateway name of up to 60 characters.")
            row["gateway"] = gateway.lower()
            if values.get("kind", "").lower() not in ("", "payment", "merchant_payment"):
                raise ValueError(f"Line {line}: only include payment transactions.")
        amount = values["amount"]
        if (
            values.get("currency", "BDT").upper() != "BDT"
            or not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", amount)
            or Decimal(amount) <= 0
        ):
            raise ValueError(f"Line {line}: use a positive BDT amount with up to two decimals.")
        row["amount"] = int(Decimal(amount) * 100)
        if kind != "settlements":
            try:
                at = datetime.fromisoformat(values["occurred_at"])
                if at.utcoffset() is None:
                    raise ValueError
                row["occurred_at"] = at.astimezone(UTC).isoformat()
            except (ValueError, OverflowError) as exc:
                raise ValueError(f"Line {line}: use an ISO timestamp with a time zone.") from exc
        records.append(row)
    return records


def match(orders, payments):
    """Reserve strong matches first. Time-window matches must be unique in both directions."""
    ids = {o["order_id"]: o for o in orders}
    refs = defaultdict(set)
    similar = defaultdict(list)
    for o in orders:
        if o["payment_reference"]:
            refs[o["payment_reference"]].add(o["order_id"])
        similar[o["customer_id"], o["amount"]].append(o)
    reserved = set()
    for p in payments:
        candidates = refs[p["payment_reference"]].copy()
        method = "Reference" if candidates else "Order ID"
        if p["order_id"] in ids:
            candidates.add(p["order_id"])
        if not candidates:
            continue
        reserved.update(candidates)
        if len(candidates) > 1:
            p["candidates"] = sorted(candidates)
        else:
            p.update(matched=ids[candidates.pop()], method=method)
    counts = Counter()
    for p in payments:
        if "matched" in p or "candidates" in p:
            continue
        at = datetime.fromisoformat(p["occurred_at"])
        choices = [
            o["order_id"]
            for o in similar[p["customer_id"], p["amount"]]
            if o["order_id"] not in reserved
            and abs((datetime.fromisoformat(o["occurred_at"]) - at).total_seconds()) <= 86400
        ]
        if choices:
            counts.update(choices)
            p["candidates"] = choices
    for p in payments:
        choices = p.get("candidates", [])
        if len(choices) == 1 and counts[choices[0]] == 1:
            p.update(matched=ids[choices[0]], method="Customer, amount & time")
            del p["candidates"]


def money(value):
    return f"{value // 100}.{value % 100:02d}" if value is not None else ""


def discrepancies(p, collected, charges, references):
    order = p.get("matched", {})
    oid = order.get("order_id")
    if not oid:
        yield "Ambiguous match" if p.get("candidates") else "Unmatched payment"
    else:
        for k in ("order_id", "customer_id", "payment_reference"):
            if p[k] and order[k] and p[k] != order[k]:
                yield "Conflicting identifiers"
                break
        if p["charged"]:
            if order["status"] == "pending":
                yield "Missing order confirmation"
            elif order["status"] == "cancelled" or (
                order["status"] == "refunded"
                and p["refund_status"] not in ("completed", "refunded")
            ):
                yield "Status mismatch"
            if collected[oid] < order["amount"]:
                yield "Partial payment"
            elif collected[oid] > order["amount"]:
                yield "Amount mismatch"
        elif (order["status"] in PAID and not collected[oid]) or (
            order["status"] == "refunded"
            and p["status"] not in ("refunded", "reversed")
            and p["refund_status"] not in ("completed", "refunded")
        ):
            yield "Status mismatch"
    repeated = references[p["gateway"], p["payment_reference"]] > 1
    if p["charged"] and (charges[oid] > 1 or repeated):
        yield "Possible duplicate"
    refund = p["status"] in ("refunded", "reversed") or p["refund_status"] in (
        "pending",
        "completed",
        "partial",
        "refunded",
    )
    if refund and order.get("status") != "refunded":
        yield "Unexpected refund"


def reconcile(orders, payments, settlements=None):
    payments = [p.copy() for p in payments]
    match(orders, payments)
    ledger = {s["transaction_id"]: s for s in settlements or []}
    charges = Counter()
    collected = Counter()
    references = Counter()
    linked = set()
    uncertain = set()
    for p in payments:
        uncertain.update(p.get("candidates", []))
        p["charged"] = p["status"] in ("success", "completed")
        if order := p.get("matched"):
            oid = order["order_id"]
            linked.add(oid)
            if p["charged"]:
                charges[oid] += 1
                collected[oid] += p["amount"]
        if p["charged"] and p["payment_reference"]:
            references[p["gateway"], p["payment_reference"]] += 1
    total = matched = excess = outstanding = clean = 0
    rows = []
    gateways = {}
    checked = 0
    for p in payments:
        issues = list(discrepancies(p, collected, charges, references))
        order = p.get("matched", {})
        amount = p["amount"]
        settlement = ledger.pop(p["transaction_id"], {})
        status = p["settlement_status"]
        if settlements is not None:
            status = settlement.get("status", "missing")
        if p["charged"] and status:
            checked += 1
            if status != "settled":
                outstanding += amount
                missing = status in ("missing", "not_applicable")
                issues.append("Missing settlement" if missing else "Settlement " + status)
            elif settlement and settlement["amount"] != amount:
                issues.append("Settlement mismatch")
                outstanding += max(0, amount - settlement["amount"])
        elif status == "settled":
            issues.append("Unexpected settlement")
        if p["charged"]:
            total += amount
            if not issues:
                matched += amount
        clean += int(not issues)
        gateway = gateways.setdefault(p["gateway"], dict(count=0, issues=0))
        gateway["count"] += 1
        gateway["issues"] += int(bool(issues))
        choices = p.get("candidates", [])
        rows.append(
            dict(
                transaction_id=p["transaction_id"],
                payment_reference=p["payment_reference"],
                order_id=order.get("order_id") or p["order_id"],
                customer_id=p["customer_id"] or order.get("customer_id", ""),
                gateway=p["gateway"],
                amount=money(amount),
                expected=money(order.get("amount")),
                occurred_at=p["occurred_at"],
                status=p["status"],
                order_status=order.get("status", ""),
                refund=p["refund_status"],
                settlement=status if status != "missing" or p["charged"] else "",
                settled_amount=money(settlement.get("amount")),
                method=p.get("method", ""),
                candidates=choices[:10],
                candidate_count=len(choices),
                issues=issues,
                supplied_order=p["order_id"],
                order_reference=order.get("payment_reference", ""),
                order_customer=order.get("customer_id", ""),
            )
        )
    for order in orders:
        oid = order["order_id"]
        excess += max(0, collected[oid] - order["amount"])
        if oid not in linked:
            issue = "Paid order without payment" if order["status"] in PAID else "Unmatched order"
            if oid in uncertain:
                issue = "Order awaiting match review"
            rows.append(
                dict(
                    order_id=oid,
                    customer_id=order["customer_id"],
                    expected=money(order["amount"]),
                    order_status=order["status"],
                    payment_reference=order["payment_reference"],
                    occurred_at=order["occurred_at"],
                    issues=[issue],
                )
            )
    for txn, s in ledger.items():
        rows.append(
            dict(
                transaction_id=txn,
                settled_amount=money(s["amount"]),
                settlement=s["status"],
                issues=["Unmatched settlement"],
            )
        )
    for i, row in enumerate(rows):
        row["row_id"] = i + 1
    return dict(
        rows=rows,
        gateways=gateways,
        total=money(total),
        matched=money(matched),
        unmatched=money(total - matched),
        excess=money(excess),
        outstanding=money(outstanding) if checked or settlements else None,
        checked=checked,
        clean=clean,
        payments=len(payments),
        orders=len(orders),
        settlements=len(settlements or []),
    )
