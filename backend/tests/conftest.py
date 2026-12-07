"""Shared test setup.

Every test gets a brand-new, empty in-memory SQLite database, so tests
never touch your real Postgres data and can't affect each other.
"""

import os
from datetime import date, timedelta

# These must be set BEFORE the app is imported, because app/config.py
# reads environment variables when it's first imported.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-secret-key"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402, F401  (registers every table with Base)
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def db_session():
    """A fresh, empty in-memory database for one test."""
    engine = create_engine(
        "sqlite://",
        # One shared connection, so every query sees the same in-memory database
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def client(db_session):
    """An HTTP client for the API that uses the test database."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


TEST_PASSWORD = "testpass123"


def register_and_login(client, email="mayank@example.com", password=TEST_PASSWORD):
    """Create a user and return the login response JSON (both tokens)."""
    client.post(
        "/auth/register",
        json={"name": "Mayank", "email": email, "password": password},
    )
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.fixture
def tokens(client):
    return register_and_login(client)


@pytest.fixture
def auth_headers(tokens):
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def days_from_today(days):
    """A date string relative to today, e.g. days_from_today(30) -> "2027-01-02".

    Tests use relative dates so they never break just because time passed.
    """
    return (date.today() + timedelta(days=days)).isoformat()


def valid_trip(**changes):
    """A valid trip body. Override any field, e.g. valid_trip(travelers=0)."""
    trip = {
        "destination": "Goa",
        "start_date": days_from_today(30),
        "end_date": days_from_today(33),
        "travelers": 2,
        "budget": 30000,
    }
    trip.update(changes)
    return trip


@pytest.fixture
def trip(client, auth_headers):
    """A trip that already exists in the database."""
    response = client.post("/trips/", json=valid_trip(), headers=auth_headers)
    assert response.status_code == 201, response.text
    return response.json()
