"""Tests run against a real Postgres database (row locks and SQL analytics need one).

Set TEST_DATABASE_URL, or use the default local database from docker-compose.
The schema is created by running the Alembic migrations, so they are tested too.
"""
import os
from datetime import datetime, timedelta, timezone

os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://saath:saath@localhost:5432/saath_test")
os.environ.update(ENV="test", DEV_LOGIN="true", ALLOWED_EMAIL_DOMAINS="goa.bits-pilani.ac.in",
                  ADMIN_EMAILS="admin@goa.bits-pilani.ac.in", SMTP_HOST="", GOOGLE_CLIENT_ID="test-client",
                  FRONTEND_DIST="/nonexistent")

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import SessionLocal, engine
from app.main import app

TABLES = "notifications, events, exposures, pool_members, pools, users"


@pytest.fixture(scope="session", autouse=True)
def schema():
    command.upgrade(Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini")), "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean():
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


def at(hours: float, days: int = 2) -> str:
    """ISO time a couple of days from now, offset by some hours from a fixed base."""
    base = (datetime.now(timezone.utc) + timedelta(days=days)).replace(minute=0, second=0, microsecond=0)
    return (base + timedelta(hours=hours)).isoformat()


def login(name: str, onboard: bool = True, anon_id: str | None = None) -> TestClient:
    """A signed-in client for a fresh campus user."""
    client = TestClient(app)
    email = f"{name.lower()}@goa.bits-pilani.ac.in"
    r = client.post("/api/auth/dev", json={"email": email, "name": name, "anon_id": anon_id})
    assert r.status_code == 200, r.text
    if onboard:
        n = sum(ord(c) for c in name) % 10**9
        r = client.patch("/api/me", json={"name": name, "phone": f"9{n:09d}"})
        assert r.status_code == 200, r.text
    return client


def trip(start: float = 0, end: float = 1, place: str = "goi", direction: str = "from_campus", seats: int = 1, **kw) -> dict:
    return {"place_id": place, "direction": direction, "earliest": at(start), "latest": at(end), "seats": seats, **kw}
