"""Preview and commit one workspace payment CSV in a database transaction."""

import json
import time
from decimal import Decimal
from hashlib import sha256

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from routers.workspaces import User, key
from services import payment_csv as csv

router = APIRouter(prefix="/v1/organizations/{org}/imports")


class Upload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=csv.MAX_BYTES)


class Preview(Upload):
    file_name: str = Field(min_length=1, max_length=160, pattern=r"^[^/\\\x00-\x1f]+$")
    customer_id: str | None = Field(None, min_length=1, max_length=64)
    new_customer: str | None = Field(None, min_length=1, max_length=100)
    mapping: dict[str, str] = Field(max_length=12)

    @model_validator(mode="after")
    def target(self):
        if bool(self.customer_id) == bool(self.new_customer):
            raise ValueError("Choose one existing customer or enter a new name.")
        if self.new_customer is not None and (
            not self.new_customer.strip() or not self.new_customer.isprintable()
        ):
            raise ValueError("Enter a customer name.")
        if self.customer_id and not self.customer_id.isprintable():
            raise ValueError("Invalid customer.")
        return self


class Commit(Preview):
    preview_id: str = Field(pattern=r"^[a-f0-9]{64}$")


@router.post("/columns")
def columns(org: str, body: Upload, user: User):
    user.require(org, "owner", "manager")
    try:
        return csv.columns(csv.read_csv(body.content)[0])
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


def existing_payments(user, org, valid):
    # Stay below SQLite's bind limit and avoid one query per payment.
    for i in range(0, len(valid), 300):
        block = valid[i : i + 300]
        args = {"org": org}
        for j, (_, p) in enumerate(block):
            args[f"tx{j}"] = p["transaction_id"]
            args[f"ref{j}"] = p["payment_reference"]
        ids = ",".join(f":tx{j}" for j in range(len(block)))
        refs = ",".join(f":ref{j}" for j in range(len(block)))
        yield from user.all(
            f"""SELECT customer_id,transaction_id,order_id,gateway,payment_reference,
              occurred_at,kind,amount_minor,currency,counterparty,status,settlement_status,refund_status
              FROM qs_imported_payments WHERE org_id=:org
              AND (transaction_id IN ({ids}) OR payment_reference IN ({refs}))""",
            **args,
        )


def inspect(org, body, user):
    user.require(org, "owner", "manager")
    name = (body.new_customer or "").strip()
    if body.customer_id:
        customer = user.one(
            """SELECT c.name FROM qs_customers c WHERE c.org_id=:org AND c.customer_id=:cid
            AND c.account_id IS NULL AND NOT EXISTS (SELECT 1 FROM qs_simulated_payments s
            WHERE s.org_id=c.org_id AND s.customer_id=c.customer_id)""",
            org=org,
            cid=body.customer_id,
        )
        if not customer:
            raise HTTPException(
                422, "Choose a workspace customer without a linked account or simulated payments."
            )
        name = customer["name"]
    try:
        valid, errors = csv.parse(body.content, body.mapping, body.customer_id)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    new, skipped = csv.classify(
        valid, existing_payments(user, org, valid), body.customer_id, errors
    )
    # Bind the preview to the exact request, actor and current duplicate decisions.
    snapshot = [org, user.uid, name, body.model_dump(exclude={"preview_id"}), skipped, errors]
    digest = sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
    sample = []
    for row in new[:5]:
        item = row.copy()
        item["amount"] = str(Decimal(item.pop("amount_minor")).scaleb(-2))
        sample.append(item)
    return {
        "customer": name,
        "preview_id": digest,
        "added": len(new),
        "skipped": len(skipped),
        "duplicate_lines": skipped,
        "errors": errors,
        "sample": sample,
    }, new


@router.post("/preview")
def preview(org: str, body: Preview, user: User):
    return inspect(org, body, user)[0]


@router.post("", status_code=201)
def commit(org: str, body: Commit, user: User):
    result, rows = inspect(org, body, user)
    if body.preview_id != result["preview_id"]:
        raise HTTPException(409, "The file, customer or existing payments changed. Preview again.")
    if result["errors"] or not rows:
        raise HTTPException(
            422, "Resolve conflicting or invalid rows and preview at least one new payment."
        )
    args = {"org": org, "cid": body.customer_id or key(), "batch": key()}
    if not body.customer_id:
        user.sql(
            "INSERT INTO qs_customers(org_id,customer_id,name) VALUES (:org,:cid,:name)",
            {**args, "name": result["customer"]},
        )
    user.sql(
        """INSERT INTO qs_payment_imports(org_id,import_id,customer_id,created_by,created_at,file_name,added,skipped)
         VALUES (:org,:batch,:cid,:uid,:at,:file,:added,:skipped)""",
        {
            **args,
            "uid": user.uid,
            "at": int(time.time()),
            "file": body.file_name,
            "added": len(rows),
            "skipped": result["skipped"],
        },
    )
    user.sql(
        """INSERT INTO qs_imported_payments
             (org_id,customer_id,import_id,transaction_id,order_id,gateway,payment_reference,
              occurred_at,kind,amount_minor,currency,counterparty,status,settlement_status,refund_status)
             VALUES (:org,:cid,:batch,:transaction_id,:order_id,:gateway,:payment_reference,
              :occurred_at,:kind,:amount_minor,:currency,:counterparty,:status,:settlement_status,:refund_status)""",
        [{**args, **p} for p in rows],
    )
    return {
        "import_id": args["batch"],
        "customer_id": args["cid"],
        "added": len(rows),
        "skipped": result["skipped"],
    }


@router.get("")
def history(org: str, user: User, offset: int = Query(0, ge=0, le=1000000)):
    user.require(org, "owner", "manager")
    rows = user.all(
        """SELECT i.import_id,i.created_at,i.file_name,i.added,i.skipped,
                   c.customer_id,c.name AS customer,coalesce(p.display_name,'Former member') AS imported_by
                   FROM qs_payment_imports i JOIN qs_customers c ON c.org_id=i.org_id AND c.customer_id=i.customer_id
                   LEFT JOIN qs_memberships m ON m.org_id=i.org_id AND m.user_id=i.created_by
                   LEFT JOIN qs_profiles p ON p.user_id=m.user_id
                   WHERE i.org_id=:org ORDER BY i.created_at DESC,i.import_id DESC LIMIT 11 OFFSET :offset""",
        org=org,
        offset=offset,
    )
    return {"items": rows[:10], "has_more": len(rows) > 10}
