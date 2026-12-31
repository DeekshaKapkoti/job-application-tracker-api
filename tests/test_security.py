import pytest

from app.models import User
from app.security import hash_password, verify_password

PASSWORD = "correct horse battery staple"


def test_hash_is_argon2_and_does_not_contain_the_password():
    hashed = hash_password(PASSWORD)
    assert hashed.startswith("$argon2id$")
    assert PASSWORD not in hashed


def test_correct_password_is_accepted():
    assert verify_password(PASSWORD, hash_password(PASSWORD)) is True


@pytest.mark.parametrize("wrong", ["", "wrong password", PASSWORD.upper(), PASSWORD + " "])
def test_wrong_password_is_rejected(wrong):
    assert verify_password(wrong, hash_password(PASSWORD)) is False


def test_same_password_gets_a_different_hash_each_time():
    """A random salt hides the fact that two users chose the same password."""
    first, second = hash_password(PASSWORD), hash_password(PASSWORD)
    assert first != second
    assert verify_password(PASSWORD, first)
    assert verify_password(PASSWORD, second)


def test_long_and_non_english_passwords_work():
    # The first 126 of 127 characters are equal, so this also proves nothing is cut off.
    password = "पासवर्ड🔑" + "x" * 119
    hashed = hash_password(password)
    assert verify_password(password, hashed)
    assert not verify_password(password[:-1] + "y", hashed)


def test_hash_survives_being_saved_in_the_users_table(session_factory):
    with session_factory() as db:
        db.add(User(email="alice@example.com", hashed_password=hash_password(PASSWORD)))
        db.commit()

    with session_factory() as db:
        stored = db.query(User).one().hashed_password
        assert len(stored) <= User.__table__.c.hashed_password.type.length
        assert verify_password(PASSWORD, stored)
