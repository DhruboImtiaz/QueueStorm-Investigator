import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from routers import workspaces

from app import app


@pytest.fixture
def api(tmp_path, monkeypatch):
    path = tmp_path / "workspaces.db"
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{path}")
    command.upgrade(Config("alembic.ini"), "head")
    monkeypatch.setattr(
        workspaces,
        "verified_identity",
        lambda uid: (uid, None if uid == "unconfirmed" else f"{uid}@example.test"),
    )
    with TestClient(app) as client:

        def call(uid, method, path, body=None, status=200):
            response = client.request(
                method,
                "/v1" + path,
                json=body,
                headers={"Authorization": f"Bearer {uid}"} if uid else {},
            )
            assert response.status_code == status, response.text
            return response.json()

        yield call, path
