import json

import pytest

from app.models import User
from app.schemas import UserCreate
from app.security import verify_password

EMAIL = "alice@example.com"
PASSWORD = "correct horse battery staple"


@pytest.fixture
def client(anonymous_client):
    """These tests start without a logged-in user."""
    return anonymous_client


def register(client, **overrides):
    return client.post(
        "/auth/register", json={"email": EMAIL, "password": PASSWORD, **overrides}
    )


def count_users(session_factory):
    with session_factory() as db:
        return db.query(User).count()


def test_register_returns_only_safe_fields(client):
    response = register(client)

    assert response.status_code == 201
    body = response.json()
    # An exact list, so adding a password or hash to the response fails this test.
    assert set(body) == {"id", "email", "created_at"}
    assert body["id"] > 0
    assert body["email"] == EMAIL
    assert body["created_at"].endswith("Z")


def test_register_stores_a_hash_and_not_the_password(client, session_factory):
    register(client)

    with session_factory() as db:
        stored = db.query(User).one().hashed_password
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored
    assert verify_password(PASSWORD, stored)


def test_password_is_not_trimmed_or_changed(client, session_factory):
    password = "  Spaces Matter 123  "
    assert register(client, password=password).status_code == 201

    with session_factory() as db:
        stored = db.query(User).one().hashed_password
    assert verify_password(password, stored)
    assert not verify_password(password.strip(), stored)


@pytest.mark.parametrize("email", [EMAIL, "ALICE@Example.COM", "  alice@example.com  "])
def test_duplicate_email_returns_409(client, session_factory, email):
    register(client)

    response = register(client, email=email, password="another long password")

    assert response.status_code == 409
    assert response.json() == {"detail": "Email is already registered"}
    # The first account is still there and keeps its own password.
    with session_factory() as db:
        assert verify_password(PASSWORD, db.query(User).one().hashed_password)


def test_different_emails_can_register(client, session_factory):
    assert register(client).status_code == 201
    assert register(client, email="bob@example.com").status_code == 201
    assert count_users(session_factory) == 2


@pytest.mark.parametrize(
    "email",
    ["", "alice", "alice@", "@example.com", "a b@example.com", "alice@example", "a" * 250 + "@example.com", None, 5],
)
def test_invalid_email_returns_422(client, session_factory, email):
    response = register(client, email=email)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "email"]
    assert count_users(session_factory) == 0


@pytest.mark.parametrize(("length", "status_code"), [(11, 422), (12, 201), (128, 201), (129, 422)])
def test_password_length_limits(client, length, status_code):
    assert register(client, password="x" * length).status_code == status_code


@pytest.mark.parametrize("password", [None, 123456789012, ["a long password"]])
def test_password_must_be_text(client, password):
    assert register(client, password=password).status_code == 422


@pytest.mark.parametrize("missing", ["email", "password"])
def test_missing_field_returns_422(client, missing):
    payload = {"email": EMAIL, "password": PASSWORD}
    del payload[missing]
    assert client.post("/auth/register", json=payload).status_code == 422


@pytest.mark.parametrize("field", ["id", "is_admin", "hashed_password"])
def test_users_cannot_set_other_fields(client, field):
    assert register(client, **{field: 1}).status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"email": EMAIL, "password": "MySecret1"},  # too short
        {"email": EMAIL, "password": "MySecret1" * 20},  # too long
        {"password": "MySecret1-long-enough"},  # email missing
        {"email": "bad", "password": "MySecret1-long-enough"},
        {"email": EMAIL, "password": ["MySecret1"]},
        ["MySecret1"],  # not an object
    ],
)
def test_error_responses_never_repeat_the_password(client, payload):
    response = client.post("/auth/register", json=payload)
    assert response.status_code == 422
    assert "MySecret1" not in response.text
    # The error still explains which field was wrong.
    assert {"loc", "msg", "type"} <= set(response.json()["detail"][0])


def test_malformed_text_returns_422_instead_of_crashing(client):
    # Half of an emoji: valid JSON, but not valid text.
    body = json.dumps({"email": EMAIL, "password": "\ud83d" * 12})
    response = client.post(
        "/auth/register", content=body, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "password"]


def test_json_without_a_content_type_header_is_still_accepted(client):
    body = json.dumps({"email": EMAIL, "password": PASSWORD})
    assert client.post("/auth/register", content=body).status_code == 201


def test_password_is_hidden_when_the_request_is_printed():
    assert PASSWORD not in repr(UserCreate(email=EMAIL, password=PASSWORD))
