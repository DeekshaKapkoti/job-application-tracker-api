import base64
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest

from app import user_crud
from app.config import get_secret_key
from app.models import User
from app.security import ALGORITHM, SECRET_KEY

EMAIL = "alice@example.com"
PASSWORD = "correct horse battery staple"


@pytest.fixture
def client(anonymous_client):
    """These tests start without a logged-in user."""
    return anonymous_client


@pytest.fixture
def alice(client):
    response = client.post("/auth/register", json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 201
    return response.json()


def login(client, email=EMAIL, password=PASSWORD):
    return client.post("/auth/login", data={"username": email, "password": password})


def get_me(client, token):
    return client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})


def make_token(user_id, age=timedelta(0), key=SECRET_KEY, algorithm=ALGORITHM, **changes):
    """Build a token by hand. A claim set to None is left out."""
    issued_at = datetime.now(timezone.utc) - age
    claims = {
        "sub": str(user_id),
        "iat": issued_at,
        "exp": issued_at + timedelta(minutes=30),
        **changes,
    }
    claims = {name: value for name, value in claims.items() if value is not None}
    return jwt.encode(claims, key, algorithm=algorithm)


def assert_token_refused(response):
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or expired token"}
    assert response.headers["WWW-Authenticate"] == "Bearer"


# --- Login ---


def test_valid_login_returns_a_token_that_works(client, alice):
    response = login(client)

    assert response.status_code == 200
    assert set(response.json()) == {"access_token", "token_type"}
    assert response.json()["token_type"] == "bearer"
    assert response.headers["Cache-Control"] == "no-store"

    me = get_me(client, response.json()["access_token"])
    assert me.status_code == 200
    # Exactly these fields: no password and no hash.
    assert me.json() == alice
    assert set(me.json()) == {"id", "email", "created_at"}


def test_login_ignores_email_capitals(client, alice):
    assert login(client, email="ALICE@Example.com").status_code == 200


@pytest.mark.parametrize("password", ["wrong password", PASSWORD.upper(), PASSWORD + " "])
def test_incorrect_password_returns_401(client, alice, password):
    response = login(client, password=password)
    assert response.status_code == 401
    assert "access_token" not in response.text


@pytest.mark.parametrize("email", ["nobody@example.com", "not-an-email"])
def test_unknown_email_gets_the_same_answer_as_a_wrong_password(client, alice, email):
    unknown = login(client, email=email)
    wrong = login(client, password="wrong password")

    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json() == {"detail": "Incorrect email or password"}


def test_unknown_email_still_checks_a_password_hash(client, monkeypatch):
    """Skipping the slow check would make unknown emails answer faster."""
    checked = []
    monkeypatch.setattr(
        user_crud, "verify_password", lambda password, hashed: checked.append(hashed) or True
    )
    # Even if the check says yes, an unknown email must not log in.
    assert login(client, email="nobody@example.com").status_code == 401
    assert len(checked) == 1


@pytest.mark.parametrize("missing", ["username", "password"])
def test_login_with_missing_field_returns_422_without_the_password(client, missing):
    form = {"username": EMAIL, "password": PASSWORD}
    del form[missing]
    response = client.post("/auth/login", data=form)
    assert response.status_code == 422
    assert PASSWORD not in response.text


# --- Token contents and expiry ---


def test_token_lasts_30_minutes_and_holds_no_personal_data(client, alice):
    token = login(client).json()["access_token"]
    claims = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

    assert claims["exp"] - claims["iat"] == 30 * 60
    assert claims["sub"] == str(alice["id"])
    assert set(claims) == {"sub", "iat", "exp"}


def test_token_works_just_before_it_expires(client, alice):
    token = make_token(alice["id"], age=timedelta(minutes=29))
    assert get_me(client, token).status_code == 200


def test_expired_token_returns_401(client, alice):
    token = make_token(alice["id"], age=timedelta(minutes=30, seconds=1))
    assert_token_refused(get_me(client, token))


# --- Missing and invalid tokens ---


@pytest.mark.parametrize(
    "headers", [{}, {"Authorization": "Bearer"}, {"Authorization": "Basic YTpi"}]
)
def test_missing_token_returns_401(client, alice, headers):
    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("token", ["garbage", "a.b.c", "..", "x" * 5000])
def test_nonsense_token_returns_401(client, alice, token):
    assert_token_refused(get_me(client, token))


def test_token_signed_with_another_key_returns_401(client, alice):
    assert_token_refused(get_me(client, make_token(alice["id"], key="attacker-key-" * 4)))


def test_token_without_a_signature_returns_401(client, alice):
    token = make_token(alice["id"], key=None, algorithm="none")
    assert_token_refused(get_me(client, token))


def test_token_changed_to_another_user_returns_401(client, alice):
    client.post("/auth/register", json={"email": "bob@example.com", "password": PASSWORD})
    header, payload, signature = login(client).json()["access_token"].split(".")

    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    claims["sub"] = str(alice["id"] + 1)
    changed = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")

    assert_token_refused(get_me(client, f"{header}.{changed}.{signature}"))


@pytest.mark.parametrize("claim", ["sub", "iat", "exp"])
def test_token_with_a_missing_claim_returns_401(client, alice, claim):
    assert_token_refused(get_me(client, make_token(alice["id"], **{claim: None})))


@pytest.mark.parametrize("subject", ["", "alice", "0", "-1", "9999", str(10**30)])
def test_token_with_an_unusable_user_id_returns_401(client, alice, subject):
    assert_token_refused(get_me(client, make_token(subject)))


def test_token_of_a_deleted_user_returns_401(client, alice, session_factory):
    token = login(client).json()["access_token"]
    with session_factory() as db:
        db.delete(db.get(User, alice["id"]))
        db.commit()
    assert_token_refused(get_me(client, token))


# --- Secret key ---


@pytest.mark.parametrize("value", [None, "", "   ", "x" * 31])
def test_missing_or_short_secret_key_is_refused(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("SECRET_KEY")
    else:
        monkeypatch.setenv("SECRET_KEY", value)
    with pytest.raises(RuntimeError, match="SECRET_KEY must be set"):
        get_secret_key()


def test_app_does_not_start_without_a_secret_key():
    result = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=Path(__file__).resolve().parents[1],
        # An empty value also stops a developer's own .env file from being used.
        env={**os.environ, "SECRET_KEY": ""},
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "SECRET_KEY must be set" in result.stderr


def test_example_settings_file_contains_no_secret():
    text = (Path(__file__).resolve().parents[1] / ".env.example").read_text(encoding="utf-8")
    assert "SECRET_KEY=" in text.splitlines()
