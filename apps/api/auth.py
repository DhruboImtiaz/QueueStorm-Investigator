"""Authenticate at Supabase and bind the verified identity to one DB transaction."""

import os
import re
from hashlib import sha256
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from storage import session


def verified_identity(token: str) -> tuple[str, str | None]:
    base = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
    if not re.fullmatch(r"https://[a-z0-9-]+\.supabase\.co", base) or not key.startswith(
        "sb_publishable_"
    ):
        raise HTTPException(503, "Authentication is not configured")
    if not token.isascii() or not token.isprintable() or len(token) > 16384:
        raise HTTPException(401, "Invalid token")
    try:
        response = httpx.get(
            f"{base}/auth/v1/user",
            headers={"apikey": key, "Authorization": f"Bearer {token}"},
            timeout=12 if os.getenv("ENV") == "development" else 5,
            follow_redirects=False,
        )
        if response.status_code in (400, 401, 403):
            raise HTTPException(401, "Invalid or expired token")
        response.raise_for_status()
        user = response.json()
        if not isinstance(user, dict) or user.get("is_anonymous"):
            raise HTTPException(403, "A registered user is required")
        email = user.get("email") if user.get("email_confirmed_at") else None
        return str(UUID(str(user["id"]))), email.strip().lower() if isinstance(email, str) else None
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise HTTPException(503, "Authentication unavailable") from exc


def verified_user(token: str) -> str:
    return verified_identity(token)[0]


def authorized(credentials: HTTPAuthorizationCredentials = Depends(HTTPBearer(auto_error=False))):
    if credentials is None:
        raise HTTPException(401, "Bearer token required")
    token = credentials.credentials
    development = os.getenv("ENV", "development") == "development"
    user_id = None if development else verified_user(token)
    with session() as execute:
        if development:
            row = execute(
                "SELECT account_id FROM qs_accounts WHERE token_hash = :digest",
                {"digest": sha256(token.encode()).hexdigest()},
            ).fetchone()
            if row is None:
                raise HTTPException(401, "Invalid token")
        else:
            role = execute("SELECT current_user AS name").fetchone()
            if role["name"] != "qs_runtime":
                raise HTTPException(503, "Restricted database role required")
            execute("SELECT set_config('qs.user_id', :uid, true)", {"uid": user_id})
            row = execute(
                "SELECT account_id FROM qs_accounts WHERE auth_user_id = CAST(:uid AS uuid)",
                {"uid": user_id},
            ).fetchone()
            if row is None:
                raise HTTPException(403, "No QueueStorm account assigned")
        yield row["account_id"], execute
