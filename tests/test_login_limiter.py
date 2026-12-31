from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import login_limiter, user_crud
from app.main import app
from app.models import LoginAttempt

ALICE = "alice@example.com"
BOB = "bob@example.com"
PASSWORD = "correct horse battery staple"


@pytest.fixture
def clock(monkeypatch):
    """A clock the tests can move forward instead of waiting."""

    class Clock:
        now = datetime(2026, 6, 1, 12, tzinfo=timezone.utc)

        def advance(self, **kwargs):
            self.now += timedelta(**kwargs)

    fake = Clock()
    monkeypatch.setattr(login_limiter, "_now", lambda: fake.now)
    return fake


@pytest.fixture
def from_address(anonymous_client):
    """Return a helper that gives a client with a chosen network address."""
    for email in (ALICE, BOB):
        payload = {"email": email, "password": PASSWORD}
        assert anonymous_client.post("/auth/register", json=payload).status_code == 201
    return lambda address: TestClient(app, client=(address, 50000))


@pytest.fixture
def client(from_address):
    return from_address("203.0.113.1")


def login(client, email=ALICE, password="wrong password"):
    return client.post("/auth/login", data={"username": email, "password": password})


def fail(client, times, email=ALICE):
    for _ in range(times):
        assert login(client, email).status_code == 401


def test_sixth_attempt_is_blocked_even_with_the_correct_password(client, clock):
    fail(client, 5)

    response = login(client, password=PASSWORD)
    assert response.status_code == 429
    assert response.json() == {"detail": "Too many login attempts. Try again later."}
    assert response.headers["Retry-After"] == "900"


def test_blocked_attempt_does_not_check_the_password(client, clock, monkeypatch):
    fail(client, 5)

    def must_not_run(*_args):
        raise AssertionError("the slow password check ran")

    monkeypatch.setattr(user_crud, "verify_password", must_not_run)
    assert login(client).status_code == 429


def test_login_works_again_after_15_minutes(client, clock):
    fail(client, 5)
    clock.advance(minutes=14, seconds=59)
    blocked = login(client, password=PASSWORD)
    assert (blocked.status_code, blocked.headers["Retry-After"]) == (429, "1")

    clock.advance(seconds=1)
    assert login(client, password=PASSWORD).status_code == 200


def test_limit_uses_a_moving_window(client, clock):
    fail(client, 1)
    clock.advance(minutes=10)
    fail(client, 4)
    assert login(client).headers["Retry-After"] == "300"

    # Only the first failure is old enough to be forgotten: one new try.
    clock.advance(minutes=5)
    fail(client, 1)
    assert login(client).status_code == 429


def test_retrying_while_blocked_does_not_extend_the_wait(client, clock):
    fail(client, 5)
    for _ in range(10):
        clock.advance(minutes=1)
        assert login(client).status_code == 429
    clock.advance(minutes=5)
    assert login(client, password=PASSWORD).status_code == 200


def test_successful_login_resets_the_count(client, clock):
    fail(client, 4)
    assert login(client, password=PASSWORD).status_code == 200
    fail(client, 5)
    assert login(client).status_code == 429


def test_unknown_email_is_limited_the_same_way(client, clock):
    """Otherwise a 429 would reveal which emails are registered."""
    fail(client, 5, email="nobody@example.com")
    fail(client, 5)
    unknown, known = login(client, "nobody@example.com"), login(client)
    assert unknown.status_code == known.status_code == 429
    assert unknown.json() == known.json()


@pytest.mark.parametrize(
    "spelling", ["ALICE@example.com", "  alice@example.com ", "Anyone <alice@EXAMPLE.com>"]
)
def test_other_spellings_of_an_email_do_not_get_extra_tries(client, clock, spelling):
    fail(client, 5)
    assert login(client, spelling).status_code == 429


def test_someone_elsewhere_cannot_lock_alice_out(client, from_address, clock):
    fail(from_address("198.51.100.7"), 5)
    assert login(client, password=PASSWORD).status_code == 200


def test_one_address_cannot_try_many_emails(client, from_address, clock):
    for number in range(20):
        fail(client, 1, email=f"user{number}@example.com")
    assert login(client, BOB, PASSWORD).status_code == 429
    assert login(from_address("198.51.100.7"), BOB, PASSWORD).status_code == 200


def test_own_login_does_not_reset_the_address_limit(client, clock):
    """An attacker with an account must not get unlimited guesses at others."""
    for number in range(20):
        fail(client, 1, email=f"user{number}@example.com")
        if number < 19:
            assert login(client, BOB, PASSWORD).status_code == 200
    assert login(client, "another@example.com").status_code == 429


@pytest.mark.parametrize(
    ("first", "second", "shared"),
    [
        ("2001:db8:1:2::1", "2001:db8:1:2:ffff::9", True),  # same /64 block
        ("2001:db8:1:2::1", "2001:db8:1:3::1", False),
        ("203.0.113.9", "::ffff:203.0.113.9", True),  # the same IPv4 address
        ("203.0.113.9", "203.0.113.10", False),
    ],
)
def test_addresses_are_grouped(from_address, clock, first, second, shared):
    fail(from_address(first), 5)
    expected = 429 if shared else 200
    assert login(from_address(second), password=PASSWORD).status_code == expected


def test_unknown_address_limits_only_the_account(session_factory):
    """Some servers hide the address. One person must not block everyone there."""
    with session_factory() as db:
        for number in range(30):
            login_limiter.start_attempt(db, f"user{number}@example.com", None)
        for _ in range(5):
            login_limiter.start_attempt(db, ALICE, None)
        with pytest.raises(login_limiter.TooManyAttempts):
            login_limiter.start_attempt(db, ALICE, None)


def test_no_email_or_address_is_stored_and_old_rows_are_removed(
    client, clock, session_factory
):
    fail(client, 2)
    with session_factory() as db:
        row = db.query(LoginAttempt).first()
        stored = f"{row.account_key} {row.address_key}"
        assert ALICE not in stored and "203.0.113.1" not in stored
        assert len(row.account_key) == len(row.address_key) == 64

    clock.advance(minutes=15)
    fail(client, 1, email=BOB)
    with session_factory() as db:
        assert db.query(LoginAttempt).count() == 1
