"""Shared SQLAlchemy connection setup for API, migrations and seed data."""

import os
from contextlib import contextmanager
from functools import lru_cache

from dotenv import load_dotenv
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

load_dotenv()


def url():
    value = os.getenv("DATABASE_URL", "sqlite:///queuestorm.sqlite3")
    if os.getenv("ENV", "development") != "development" and not value.startswith(
        "postgresql+psycopg://"
    ):
        raise RuntimeError("Set DATABASE_URL to a PostgreSQL psycopg URL")
    return value


@lru_cache(maxsize=1)
def _engine(value):
    db = create_engine(value, pool_pre_ping=True, hide_parameters=True)
    if db.dialect.name == "sqlite":

        @event.listens_for(db, "connect")
        def enable_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys = ON")

    return db


def engine():
    return _engine(url())


@contextmanager
def session():
    with Session(engine()) as db, db.begin():

        def execute(sql, params=None):
            result = db.execute(text(sql), params or {})
            return result.mappings() if result.returns_rows else result

        yield execute
