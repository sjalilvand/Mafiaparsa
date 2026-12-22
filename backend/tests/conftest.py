"""Pytest fixtures: fresh test DB, TestClient with lifespan (seeds data), helpers."""

import os
import sys
from pathlib import Path

# Ensure backend/ is on sys.path and env vars are set BEFORE app imports.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///./test_mafia.db"
os.environ["OTP_DEV_MODE"] = "true"
os.environ["SECRET_KEY"] = "test-secret"
os.environ["ADMIN_PHONE"] = "09120000000"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


_counter = {"n": 0}


def make_user(client: TestClient, username: str | None = None) -> dict:
    """Create a user via the OTP flow and return {'id', 'token', 'headers'}."""
    _counter["n"] += 1
    seq = _counter["n"]
    phone = f"0912345{seq:04d}"
    r = client.post("/api/auth/login", json={"phone": phone})
    assert r.status_code == 200, r.text
    otp = r.json()["dev_otp"]
    r = client.post("/api/auth/verify-otp", json={"phone": phone, "code": otp})
    assert r.status_code == 200, r.text
    data = r.json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    if username:
        # Suffix keeps usernames unique across tests sharing one database.
        r = client.patch("/api/users/me", json={"username": f"{username}{seq}"}, headers=headers)
        assert r.status_code == 200, r.text
    return {"id": data["user_id"], "phone": phone, "token": data["access_token"], "headers": headers}


@pytest.fixture()
def db_session():
    from app.core.database import Base, SessionLocal, engine

    Base.metadata.create_all(bind=engine)  # idempotent; also covers engine-only tests
    from app.seed import seed_all

    seed_db = SessionLocal()
    try:
        seed_all(seed_db)
    finally:
        seed_db.close()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
