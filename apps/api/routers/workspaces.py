"""Organization onboarding, team management and scoped support operations."""

import json
import secrets
import time
from dataclasses import dataclass
from hashlib import sha256
from typing import Annotated, Callable, Literal
from uuid import uuid4

from auth import verified_identity
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from services.cases import SLA_HOURS, analyze, event, intake, timeline, transition
from sqlalchemy.exc import IntegrityError
from storage import session, url

router = APIRouter(prefix="/v1")
bearer = HTTPBearer(auto_error=False)


def key():
    return str(uuid4())


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Name(Form):
    name: str = Field(min_length=1, max_length=80)


class Role(Form):
    role: Literal["manager", "agent"]


class Invitation(Role):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Claim(Form):
    token: str = Field(min_length=40, max_length=80)


class NewTicket(Form):
    customer: str | None = Field(default=None, min_length=1, max_length=100)
    customer_id: str | None = Field(default=None, min_length=1, max_length=64)
    complaint: str = Field(min_length=1, max_length=8000)


class Assignment(Form):
    user_id: str = Field(min_length=1, max_length=64)


class Note(Form):
    text: str = Field(min_length=1, max_length=3000)


@dataclass
class Actor:
    uid: str
    email: str
    sql: Callable
    postgres: bool

    def bind(self, setting, value):
        if self.postgres:
            self.sql(
                "SELECT set_config(:setting,:value,true)", {"setting": setting, "value": value}
            )

    def one(self, query, **args):
        row = self.sql(query, args).fetchone()
        return dict(row) if row else None

    def all(self, query, **args):
        return [dict(r) for r in self.sql(query, args)]

    def require(self, org, *roles):
        self.bind("qs.org_id", org)
        row = self.one(
            "SELECT role FROM qs_memberships WHERE org_id=:org AND user_id=:uid",
            org=org,
            uid=self.uid,
        )
        if not row:
            raise HTTPException(404, "Workspace not found")
        if roles and row["role"] not in roles:
            raise HTTPException(403, "Insufficient permissions")
        return row["role"]


def current(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    if not credentials:
        raise HTTPException(401, "Sign in to continue")
    uid, email = verified_identity(credentials.credentials)
    if not email:
        raise HTTPException(403, "Confirm your email first")
    try:
        with session() as execute:
            actor = Actor(uid, email, execute, url().startswith("postgresql"))
            if actor.postgres:
                if actor.one("SELECT current_user AS name")["name"] != "qs_runtime":
                    raise HTTPException(503, "Restricted database role required")
                actor.bind("qs.user_id", uid)
                actor.bind("qs.email", email)
            yield actor
    except IntegrityError as exc:
        raise HTTPException(409, "Record already exists or is still in use") from exc


User = Annotated[Actor, Depends(current, scope="function")]


def ensure_profile(user):
    user.sql(
        """INSERT INTO qs_profiles (user_id,display_name) VALUES (:uid,:name)
                ON CONFLICT(user_id) DO NOTHING""",
        {"uid": user.uid, "name": user.email.split("@")[0][:80]},
    )


@router.get("/me")
def me(user: User):
    profile = user.one("SELECT display_name FROM qs_profiles WHERE user_id=:uid", uid=user.uid)
    return {
        "user_id": user.uid,
        "email": user.email,
        "name": profile["display_name"] if profile else user.email.split("@")[0],
        "organizations": user.all(
            """SELECT o.org_id,o.name,m.role FROM qs_organizations o
            JOIN qs_memberships m ON o.org_id=m.org_id WHERE m.user_id=:uid ORDER BY o.name,o.org_id""",
            uid=user.uid,
        ),
    }


@router.put("/me")
def edit_profile(body: Name, user: User):
    ensure_profile(user)
    user.sql(
        "UPDATE qs_profiles SET display_name=:name WHERE user_id=:uid",
        {"name": body.name, "uid": user.uid},
    )
    return me(user)


@router.post("/organizations", status_code=201)
def register(body: Name, user: User):
    ensure_profile(user)
    org = key()
    user.sql(
        "INSERT INTO qs_organizations (org_id,name,owner_id,created_at) VALUES (:org,:name,:uid,:at)",
        {"org": org, "name": body.name, "uid": user.uid, "at": int(time.time())},
    )
    user.sql(
        "INSERT INTO qs_memberships (org_id,user_id,role) VALUES (:org,:uid,'owner')",
        {"org": org, "uid": user.uid},
    )
    return {"org_id": org, "name": body.name, "role": "owner"}


@router.patch("/organizations/{org}")
def rename(org: str, body: Name, user: User):
    user.require(org, "owner")
    user.sql(
        "UPDATE qs_organizations SET name=:name WHERE org_id=:org", {"name": body.name, "org": org}
    )
    return {"name": body.name}


@router.get("/organizations/{org}/team")
def team(org: str, user: User):
    role = user.require(org)
    members = user.all(
        """SELECT p.display_name,m.user_id,m.role FROM qs_memberships m JOIN qs_profiles p
         ON m.user_id=p.user_id WHERE m.org_id=:org ORDER BY p.display_name""",
        org=org,
    )
    invites = (
        user.all(
            """SELECT invite_id,email,role,expires_at FROM qs_invitations
        WHERE org_id=:org AND accepted_by IS NULL ORDER BY expires_at DESC""",
            org=org,
        )
        if role == "owner"
        else []
    )
    return {"members": members, "invitations": invites}


@router.patch("/organizations/{org}/members/{uid}")
def change_role(org: str, uid: str, body: Role, user: User):
    user.require(org, "owner")
    row = user.one(
        """UPDATE qs_memberships SET role=:role WHERE org_id=:org AND user_id=:uid
        AND role<>'owner' RETURNING role""",
        role=body.role,
        org=org,
        uid=uid,
    )
    if not row:
        raise HTTPException(404, "Member cannot be edited")
    return row


@router.delete("/organizations/{org}/members/{uid}")
def remove(org: str, uid: str, user: User):
    user.require(org, "owner")
    affected = user.all(
        """SELECT ticket_id,coalesce(stage,status) AS state,revision FROM qs_tickets
                       WHERE org_id=:org AND assignee=:uid"""
        + (" FOR UPDATE" if user.postgres else ""),
        org=org,
        uid=uid,
    )
    for t in affected:
        event(
            user,
            org,
            t["ticket_id"],
            t["revision"] + 1,
            "member_removed",
            t["state"],
            t["state"],
            f"Removed {uid} from assignment",
        )
    # Reassign outstanding work without discarding pending resolution notes.
    user.sql(
        """UPDATE qs_tickets SET revision=revision+1,assignee=CASE WHEN status='resolved' THEN NULL ELSE :owner END
        WHERE org_id=:org AND assignee=:uid""",
        {"org": org, "uid": uid, "owner": user.uid},
    )
    row = user.one(
        """DELETE FROM qs_memberships WHERE org_id=:org AND user_id=:uid
                    AND role<>'owner' RETURNING user_id""",
        org=org,
        uid=uid,
    )
    if not row:
        raise HTTPException(404, "Member cannot be removed")
    return row


@router.post("/organizations/{org}/invitations", status_code=201)
def invite(org: str, body: Invitation, user: User):
    user.require(org, "owner")
    email = body.email.lower()
    if email == user.email:
        raise HTTPException(409, "You already own this workspace")
    now = int(time.time())
    user.sql(
        """DELETE FROM qs_invitations WHERE org_id=:org AND email=:email
        AND expires_at<=:now AND accepted_by IS NULL""",
        {"org": org, "email": email, "now": now},
    )
    token = secrets.token_urlsafe(32)
    expires = now + 7 * 86400
    user.sql(
        """INSERT INTO qs_invitations (invite_id,org_id,email,role,token_hash,expires_at)
         VALUES (:id,:org,:email,:role,:digest,:expires)""",
        {
            "id": key(),
            "org": org,
            "email": email,
            "role": body.role,
            "digest": sha256(token.encode()).hexdigest(),
            "expires": expires,
        },
    )
    return {"token": token, "expires_at": expires}


@router.delete("/organizations/{org}/invitations/{invite_id}")
def revoke(org: str, invite_id: str, user: User):
    user.require(org, "owner")
    row = user.one(
        """DELETE FROM qs_invitations WHERE org_id=:org AND invite_id=:id
        AND accepted_by IS NULL RETURNING invite_id""",
        org=org,
        id=invite_id,
    )
    if not row:
        raise HTTPException(404, "Invitation not found")
    return row


@router.post("/invitations/accept")
def accept(body: Claim, user: User):
    digest = sha256(body.token.encode()).hexdigest()
    user.bind("qs.invite", digest)
    ensure_profile(user)
    # Membership and consumption commit together. A previously claimed invitation
    # must never authorize another membership, even after the first is removed.
    params = {"uid": user.uid, "digest": digest, "email": user.email, "now": int(time.time())}
    pending = """token_hash=:digest AND email=:email AND accepted_by IS NULL AND expires_at>:now"""
    inserted = user.sql(
        f"""INSERT INTO qs_memberships (org_id,user_id,role)
            SELECT org_id,:uid,role FROM qs_invitations WHERE {pending}""",
        params,
    )
    invalid = "Invitation expired, already used, or for another email"
    if inserted.rowcount != 1:
        raise HTTPException(404, invalid)
    row = user.one(
        f"UPDATE qs_invitations SET accepted_by=:uid WHERE {pending} RETURNING org_id,role",
        **params,
    )
    if not row:
        raise HTTPException(404, invalid)
    return row


def visible(user, org, tid=None, customer=None):
    role = user.require(org)
    condition = "t.org_id=:org"
    args = {"org": org}
    if role == "agent":
        condition += " AND t.assignee=:uid"
        args["uid"] = user.uid
    if tid:
        condition += " AND t.ticket_id=:ticket"
        args["ticket"] = tid
    if customer:
        condition += " AND t.customer_id=:cid AND t.ticket_id<>:current"
        args.update(cid=customer["customer_id"], current=customer["ticket_id"])
    rows = user.all(
        f"""SELECT t.ticket_id,coalesce(t.stage,t.status) AS status,t.complaint,t.assignee,t.resolution,t.created_at,
        t.revision,t.reopened_at,t.portal_id,
        (SELECT i.result_json FROM qs_ticket_investigations i WHERE i.org_id=t.org_id AND i.ticket_id=t.ticket_id
         ORDER BY i.created_at DESC LIMIT 1) AS snapshot,
        c.name AS customer,c.account_id,t.customer_id FROM qs_tickets t JOIN qs_customers c
        ON t.org_id=c.org_id AND t.customer_id=c.customer_id WHERE {condition}
        ORDER BY t.created_at DESC,t.ticket_id DESC LIMIT 100""",
        **args,
    )
    for row in rows:
        latest = json.loads(row.pop("snapshot") or "{}")
        row["priority"] = latest.get("severity", "medium")
        row["department"] = latest.get("department", "customer_support")
        start = row.pop("reopened_at") or row["created_at"]
        row["due_at"] = (
            None
            if row["status"] in ("resolved", "closed")
            else start + 3600 * SLA_HOURS[row["priority"]]
        )
        row["from_portal"] = bool(row.pop("portal_id"))
        if tid:
            row["latest"] = latest or None
        else:
            row.pop("account_id")
    return rows


def ticket(user, org, tid):
    rows = visible(user, org, tid)
    if not rows:
        raise HTTPException(404, "Ticket not found")
    return rows[0]


@router.get("/organizations/{org}/tickets")
def tickets(org: str, user: User):
    rows = visible(user, org)
    if not rows:
        return rows
    # Count every approval, including earlier cycles of a reopened ticket. Only
    # read timestamps for the visible page, never reasons or other agents' cases.
    by_id = {row["ticket_id"]: row for row in rows}
    for row in rows:
        row["resolution_times"] = []
    params = {f"id{i}": tid for i, tid in enumerate(by_id)}
    slots = ",".join(f":{key}" for key in params)
    approvals = user.all(
        f"""SELECT ticket_id,created_at FROM qs_case_events
        WHERE org_id=:org AND action='approved' AND ticket_id IN ({slots})
        ORDER BY created_at""",
        org=org,
        **params,
    )
    for approval in approvals:
        by_id[approval["ticket_id"]]["resolution_times"].append(approval["created_at"])
    return rows


@router.get("/organizations/{org}/customers")
def customers(org: str, user: User):
    user.require(org, "owner", "manager")
    rows = user.all(
        """SELECT customer_id,name, (account_id IS NULL AND NOT EXISTS (
      SELECT 1 FROM qs_simulated_payments s WHERE s.customer_id=c.customer_id AND s.org_id=c.org_id
      )) AS can_import FROM qs_customers c WHERE c.org_id=:org
      ORDER BY name,customer_id""",
        org=org,
    )
    for row in rows:
        row["can_import"] = bool(row["can_import"])
    return rows


@router.post("/organizations/{org}/tickets", status_code=201)
def create_ticket(org: str, body: NewTicket, user: User):
    user.require(org, "owner", "manager")
    if bool(body.customer) == bool(body.customer_id):
        raise HTTPException(422, "Choose an existing customer or enter a new name")
    cid = body.customer_id or key()
    tid = "QS-" + key()[:8].upper()
    if body.customer_id:
        if not user.one(
            "SELECT 1 FROM qs_customers WHERE org_id=:org AND customer_id=:cid", org=org, cid=cid
        ):
            raise HTTPException(404, "Customer not found")
    else:
        user.sql(
            "INSERT INTO qs_customers (org_id,customer_id,name) VALUES (:org,:cid,:name)",
            {"org": org, "cid": cid, "name": body.customer},
        )
    intake(user, org, tid, cid, body.complaint)
    return {"ticket_id": tid}


@router.get("/organizations/{org}/tickets/{tid}")
def details(org: str, tid: str, user: User):
    data = ticket(user, org, tid)
    payments = timeline(user, org, data)
    for payment in payments:
        minor = payment.pop("amount_minor")
        payment["amount"] = f"{minor // 100}.{minor % 100:02d}"
    data["linked"] = bool(data.pop("account_id"))
    history = user.all(
        """SELECT e.actor,e.revision,e.action,e.previous_state,e.next_state,e.reason,e.created_at,
        p.display_name FROM qs_case_events e LEFT JOIN qs_profiles p ON p.user_id=e.actor
        WHERE e.org_id=:org AND e.ticket_id=:tid ORDER BY e.revision DESC""",
        org=org,
        tid=tid,
    )
    files = user.all(
        """SELECT slot,file_name,audience,created_at FROM qs_case_files
               WHERE org_id=:org AND ticket_id=:tid ORDER BY created_at""",
        org=org,
        tid=tid,
    )
    comments = user.all(
        """SELECT c.body,c.created_at,COALESCE(p.display_name,'Former member') AS display_name
        FROM qs_comments c
        LEFT JOIN qs_memberships m ON m.org_id=c.org_id AND m.user_id=c.author
        LEFT JOIN qs_profiles p ON p.user_id=m.user_id
        WHERE c.org_id=:org AND c.ticket_id=:tid ORDER BY c.created_at,c.comment_id""",
        org=org,
        tid=tid,
    )
    return {
        **data,
        "comments": comments,
        "events": history,
        "files": files,
        "payments": payments,
        "previous": visible(user, org, customer=data),
    }


@router.post("/organizations/{org}/tickets/{tid}/assign")
def assign(org: str, tid: str, body: Assignment, user: User):
    user.require(org, "owner", "manager")
    if not user.one(
        "SELECT 1 FROM qs_memberships WHERE org_id=:org AND user_id=:uid", org=org, uid=body.user_id
    ):
        raise HTTPException(404, "Member not found")
    t = ticket(user, org, tid)
    if t["status"] in ("resolved", "closed", "review", "awaiting_customer"):
        raise HTTPException(409, "Resume or return this ticket before assigning it.")
    return transition(user, org, t, "assigned", "assigned", body.user_id, assignee=body.user_id)


@router.post("/organizations/{org}/tickets/{tid}/comments", status_code=201)
def comment(org: str, tid: str, body: Note, user: User):
    ticket(user, org, tid)
    user.sql(
        """INSERT INTO qs_comments (org_id,ticket_id,comment_id,author,body,created_at)
        VALUES (:org,:tid,:id,:uid,:text,:at)""",
        {
            "org": org,
            "tid": tid,
            "id": key(),
            "uid": user.uid,
            "text": body.text,
            "at": int(time.time()),
        },
    )
    return {"saved": True}


@router.post("/organizations/{org}/tickets/{tid}/investigate", status_code=201)
def investigate(org: str, tid: str, user: User):
    return analyze(user, org, ticket(user, org, tid))


@router.post("/organizations/{org}/tickets/{tid}/submit")
def submit(org: str, tid: str, body: Note, user: User):
    t = ticket(user, org, tid)
    if t["assignee"] != user.uid or t["status"] != "assigned":
        raise HTTPException(409, "Only the assignee can submit an investigating ticket")
    return transition(user, org, t, "submitted", "review", body.text, resolution=body.text)


class Decision(Note):
    revision: int = Field(ge=0)


@router.post("/organizations/{org}/tickets/{tid}/approve")
def approve(org: str, tid: str, user: User, body: Decision | None = None):
    user.require(org, "owner", "manager")
    t = ticket(user, org, tid)
    if t["status"] != "review":
        raise HTTPException(409, "Ticket must be awaiting review")
    if not body:
        raise HTTPException(422, "Enter an approval reason and review the current proposal")
    if body.revision != t["revision"]:
        raise HTTPException(409, "The proposal changed. Refresh before approving.")
    return transition(user, org, t, "approved", "resolved", body.text, resolution=t["resolution"])


class Change(Decision):
    action: Literal["request", "resume", "escalate", "return", "reopen", "close"]


@router.post("/organizations/{org}/tickets/{tid}/transition")
def change(org: str, tid: str, body: Change, user: User):
    t = ticket(user, org, tid)
    if body.action in ("return", "close", "reopen"):
        user.require(org, "owner", "manager")
    allowed = {
        "request": {"assigned": "awaiting_customer"},
        "resume": {"awaiting_customer": "assigned", "escalated": "assigned"},
        "escalate": {"assigned": "escalated"},
        "return": {"review": "assigned"},
        "reopen": {"resolved": "reopened"},
        "close": {"resolved": "closed"},
    }
    state = allowed[body.action].get(t["status"])
    if not state or t["revision"] != body.revision:
        raise HTTPException(409, "This action is unavailable. Refresh the ticket.")
    return transition(user, org, t, body.action, state, body.text, resolution=t["resolution"])
