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
def client(session_factory):
    """Return a test client whose requests use the test database."""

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
