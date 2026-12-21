"""Disposable loopback API for the browser check. No production credentials or data."""

import os
import tempfile
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from fastapi import HTTPException


def identity(token):
    if token != "synthetic-test":
        raise HTTPException(401)
    return "browser-owner", "browser@example.test"


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(ENV="development", DATABASE_URL=f"sqlite:///{Path(tmp) / 'qa.db'}")
        os.environ["REDIS_URL"] = ""
        from routers import workspaces

        from app import app

        command.upgrade(Config("alembic.ini"), "head")
        workspaces.verified_identity = identity
        uvicorn.run(app, host="127.0.0.1", port=8000)
