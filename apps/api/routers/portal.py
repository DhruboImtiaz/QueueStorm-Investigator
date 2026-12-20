"""Customers can only follow their own submissions through an active grant."""

import base64
import binascii
import time
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field
from routers.workspaces import Form, User, ensure_profile, key, ticket
from services.cases import intake, transition

router = APIRouter(prefix="/v1")


class Access(Form):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    customer_id: str = Field(min_length=1, max_length=64)


class Complaint(Form):
    complaint: str = Field(min_length=1, max_length=7800)
    reference: str = Field(default="", max_length=100, pattern=r"^[\w./:-]*$")


class Response(Form):
    action: Literal["reply", "reopen"]
    text: str = Field(min_length=1, max_length=3000)
    revision: int = Field(ge=0)


class File(Form):
    file_name: str = Field(
        min_length=5, max_length=100, pattern=r"^[\w ()-][\w ()-]*\.(txt|png|jpg|jpeg|pdf)$"
    )
    content: str = Field(min_length=1, max_length=699052)


@router.get("/organizations/{org}/portal")
def contacts(org: str, user: User):
    user.require(org, "owner")
    return user.all(
        """SELECT access_id,customer_id,email FROM qs_portal_access
                    WHERE org_id=:org ORDER BY email""",
        org=org,
    )


@router.post("/organizations/{org}/portal", status_code=201)
def grant(org: str, body: Access, user: User):
    user.require(org, "owner")
    if not user.one(
        "SELECT 1 FROM qs_customers WHERE org_id=:org AND customer_id=:cid",
        org=org,
        cid=body.customer_id,
    ):
        raise HTTPException(404, "Customer not found")
    aid = key()
    user.sql(
        """INSERT INTO qs_portal_access (access_id,org_id,customer_id,email)
              VALUES (:aid,:org,:cid,:email)""",
        dict(aid=aid, org=org, cid=body.customer_id, email=body.email.lower()),
    )
    return {"access_id": aid}


@router.delete("/organizations/{org}/portal/{aid}")
def revoke(org: str, aid: str, user: User):
    user.require(org, "owner")
    if not user.one(
        "DELETE FROM qs_portal_access WHERE org_id=:org AND access_id=:aid RETURNING access_id",
        org=org,
        aid=aid,
    ):
        raise HTTPException(404, "Grant not found")
    return {"revoked": True}


@router.get("/portal")
def available(user: User):
    return user.all(
        """SELECT a.access_id,o.name FROM qs_portal_access a
      JOIN qs_organizations o ON o.org_id=a.org_id WHERE a.email=:email ORDER BY o.name""",
        email=user.email,
    )


def access(user, aid):
    row = user.one(
        "SELECT org_id,customer_id FROM qs_portal_access WHERE access_id=:aid AND email=:email",
        aid=aid,
        email=user.email,
    )
    if not row:
        raise HTTPException(404, "Portal access unavailable")
    user.bind("qs.org_id", row["org_id"])
    user.bind("qs.portal_id", aid)
    return row


@router.post("/portal/{aid}/tickets", status_code=201)
def submit(aid: str, body: Complaint, user: User):
    grant = access(user, aid)
    ensure_profile(user)
    tid = "QS-" + key()[:8].upper()
    text = body.complaint
    if body.reference:
        text += f"\nPayment reference {body.reference}"
    intake(user, grant["org_id"], tid, grant["customer_id"], text, aid)
    return {"ticket_id": tid}


def own(user, aid, tid=None):
    grant = access(user, aid)
    condition = " AND ticket_id=:tid" if tid else ""
    rows = user.all(
        """SELECT ticket_id,complaint,coalesce(stage,status) AS status,created_at,
        revision,CASE WHEN status='resolved' THEN resolution END AS resolution
        FROM qs_tickets WHERE org_id=:org AND customer_id=:cid AND requester=:uid AND portal_id=:aid"""
        + condition
        + " ORDER BY created_at DESC,ticket_id DESC",
        org=grant["org_id"],
        cid=grant["customer_id"],
        uid=user.uid,
        aid=aid,
        tid=tid,
    )
    if tid and not rows:
        raise HTTPException(404, "Complaint not found")
    return grant["org_id"], rows


@router.get("/portal/{aid}/tickets")
def complaints(aid: str, user: User):
    return own(user, aid)[1]


@router.get("/portal/{aid}/tickets/{tid}")
def track(aid: str, tid: str, user: User):
    org, rows = own(user, aid, tid)
    messages = user.all(
        """SELECT action,reason,created_at FROM qs_case_events WHERE org_id=:org
        AND ticket_id=:tid AND action IN ('request','reply','customer_reopen') ORDER BY revision""",
        org=org,
        tid=tid,
    )
    files = user.all(
        """SELECT file_name,slot FROM qs_case_files WHERE org_id=:org AND ticket_id=:tid
        AND audience='customer' AND author=:uid ORDER BY slot""",
        org=org,
        tid=tid,
        uid=user.uid,
    )
    return {**rows[0], "messages": messages, "files": files}


@router.post("/portal/{aid}/tickets/{tid}/respond")
def respond(aid: str, tid: str, body: Response, user: User):
    org, rows = own(user, aid, tid)
    t = rows[0]
    if t["revision"] != body.revision:
        raise HTTPException(409, "Complaint changed. Refresh before responding.")
    if body.action == "reply" and t["status"] == "awaiting_customer":
        t["assignee"] = user.one(
            "SELECT assignee FROM qs_tickets WHERE org_id=:org AND ticket_id=:tid", org=org, tid=tid
        )["assignee"]
        return transition(user, org, t, "reply", "assigned", body.text)
    if body.action == "reopen" and t["status"] == "resolved":
        return transition(user, org, t, "customer_reopen", "reopened", body.text)
    raise HTTPException(409, "This action is unavailable at this stage")


def save_file(user, org, t, body, customer=False):
    if t["status"] in ("review", "resolved", "closed"):
        raise HTTPException(409, "Evidence can only be added to active tickets")
    try:
        data = base64.b64decode(body.content, validate=True)
        ext = body.file_name.rsplit(".", 1)[1]
        if ext == "txt":
            valid = "\x00" not in data.decode("utf-8")
        else:
            signatures = {
                "pdf": b"%PDF-",
                "png": b"\x89PNG\r\n\x1a\n",
                "jpg": b"\xff\xd8\xff",
                "jpeg": b"\xff\xd8\xff",
            }
            valid = data.startswith(signatures[ext])
        if not valid or not 0 < len(data) <= 524288:
            raise ValueError
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(
            422, "Use a valid text, PDF, PNG or JPEG file of at most 512 KiB"
        ) from exc
    tid = t["ticket_id"]
    audience = "customer" if customer else "internal"
    count = user.one(
        """SELECT count(*) AS n FROM qs_case_files
            WHERE org_id=:org AND ticket_id=:tid AND audience=:audience""",
        org=org,
        tid=tid,
        audience=audience,
    )["n"]
    if count >= 5:
        raise HTTPException(409, "Five files already attached for this audience")
    slot = count + (1 if customer else 6)
    user.sql(
        """INSERT INTO qs_case_files (org_id,ticket_id,slot,author,audience,file_name,content,created_at)
      VALUES (:org,:tid,:slot,:uid,:audience,:name,:content,:at)""",
        dict(
            org=org,
            tid=tid,
            slot=slot,
            uid=user.uid,
            audience=audience,
            name=body.file_name,
            content=body.content,
            at=int(time.time()),
        ),
    )
    return {"slot": slot}


@router.post("/portal/{aid}/tickets/{tid}/files", status_code=201)
def upload(aid: str, tid: str, body: File, user: User):
    org, rows = own(user, aid, tid)
    return save_file(user, org, rows[0], body, True)


@router.post("/organizations/{org}/tickets/{tid}/files", status_code=201)
def attach(org: str, tid: str, body: File, user: User):
    return save_file(user, org, ticket(user, org, tid), body)


@router.get("/organizations/{org}/tickets/{tid}/files/{slot}")
def download(org: str, tid: str, slot: int, user: User):
    ticket(user, org, tid)
    row = user.one(
        "SELECT file_name,content FROM qs_case_files WHERE org_id=:org AND ticket_id=:tid AND slot=:slot",
        org=org,
        tid=tid,
        slot=slot,
    )
    if not row:
        raise HTTPException(404, "Attachment not found")
    return row
