from unittest.mock import patch

import httpx
import pytest
from auth import verified_identity, verified_user
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import app

URL = "https://example.supabase.co"
UID = "16fcca19-bf6e-46a4-89f3-15a9b5b3ae0f"


@pytest.fixture(autouse=True)
def production(monkeypatch):
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("SUPABASE_URL", URL)
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_test")


def answer(status, payload):
    return httpx.Response(status, json=payload, request=httpx.Request("GET", URL))


def test_identity_comes_from_verified_user():
    with patch(
        "auth.httpx.get",
        return_value=answer(200, {"id": UID, "user_metadata": {"account_id": "other"}}),
    ) as get:
        assert verified_user("access-token") == UID
        assert get.call_args.args[0] == URL + "/auth/v1/user"
        assert get.call_args.kwargs["headers"]["Authorization"] == "Bearer access-token"


@pytest.mark.parametrize(
    "status,body,expected",
    [
        (401, {}, 401),
        (403, {}, 401),
        (200, {"id": "bad"}, 503),
        (200, {"id": UID, "is_anonymous": True}, 403),
        (500, {}, 503),
        (302, {}, 503),
    ],
)
def test_denied_before_database(status, body, expected):
    with patch("auth.httpx.get", return_value=answer(status, body)), patch("auth.session") as db:
        with TestClient(app) as client:
            result = client.get("/investigations/T1", headers={"Authorization": "Bearer demo"})
        assert result.status_code == expected
        db.assert_not_called()


def test_bad_config_never_forwards_token(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co.invalid")
    with patch("auth.httpx.get") as get, pytest.raises(HTTPException) as error:
        verified_user("token")
    assert error.value.status_code == 503
    get.assert_not_called()


def test_invitation_identity_requires_confirmed_supabase_email():
    user = {
        "id": UID,
        "email": "Person@Example.test",
        "user_metadata": {"email": "owner@example.test", "email_confirmed_at": "fake"},
    }
    with patch("auth.httpx.get", return_value=answer(200, user)):
        assert verified_identity("token") == (UID, None)
    user["email_confirmed_at"] = "2026-01-01T00:00:00Z"
    with patch("auth.httpx.get", return_value=answer(200, user)):
        assert verified_identity("token") == (UID, "person@example.test")
