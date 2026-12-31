"""Shared pytest setup. Pytest loads this file automatically."""

import os

# Must be set before importing the app, so tests never open job_tracker.db
# or use a real key.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-only-key-that-is-not-used-anywhere-else"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db, make_engine
from app.main import app
from app.models import User
from app.security import create_access_token


@pytest.fixture
def session_factory():
    """Give each test its own empty in-memory database."""
    # StaticPool shares one connection; otherwise each connection to an
    # in-memory SQLite database would see a different, empty database.
    engine = make_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    yield sessionmaker(autocommit=False, autoflush=False, bind=engine)
    engine.dispose()


@pytest.fixture
def anonymous_client(session_factory):
    """Return a client that is not logged in and uses the test database."""

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def add_user(session_factory):
    """Return a helper that saves a user directly and returns the new ID.

    Skipping the slow password hash keeps the tests fast. Registering and
    logging in for real is tested in test_auth.py and test_login.py.
    """

    def _add(email):
        with session_factory() as db:
            user = User(email=email, hashed_password="not-a-real-hash")
            db.add(user)
            db.commit()
            return user.id

    return _add


@pytest.fixture
def log_in(anonymous_client, add_user):
    """Return a helper that creates a user and returns a client logged in as them."""

    def _log_in(email):
        token = create_access_token(add_user(email))
        return TestClient(app, headers={"Authorization": f"Bearer {token}"})

    return _log_in


@pytest.fixture
def client(log_in):
    """Return a client logged in as Alice."""
    return log_in("alice@example.com")


@pytest.fixture
def create_application(client):
    """Return a helper that creates an application; keyword arguments override defaults."""

    def _create(**overrides):
        payload = {
            "company_name": "TechNova",
            "job_title": "Backend Developer",
            "application_date": "2026-04-10",
            "status": "applied",
            "interview_round": 1,
            "notes": "Sample note",
            "result": "pending",
            **overrides,
        }
        response = client.post("/applications", json=payload)
        assert response.status_code == 201
        return response.json()

    return _create


@pytest.fixture
def create_interview(client):
    """Return a helper that creates an interview for an application."""

    def _create(application_id, **overrides):
        payload = {
            "application_id": application_id,
            "interview_date": "2026-11-15T10:00:00Z",
            "interview_round": 1,
            "interview_type": "technical",
            **overrides,
        }
        response = client.post("/interviews/", json=payload)
        assert response.status_code == 201
        return response.json()

    return _create
