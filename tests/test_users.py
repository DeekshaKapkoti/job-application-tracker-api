from datetime import timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import User


def test_user_is_saved_with_id_and_utc_creation_time(session_factory):
    with session_factory() as db:
        db.add(User(email="alice@example.com", hashed_password="fake-hash"))
        db.commit()

    with session_factory() as db:
        user = db.query(User).one()
        assert user.id > 0
        assert user.email == "alice@example.com"
        assert user.created_at.tzinfo == timezone.utc


def test_database_rejects_duplicate_email(session_factory):
    with session_factory() as db:
        db.add(User(email="alice@example.com", hashed_password="hash-1"))
        db.commit()

        db.add(User(email="alice@example.com", hashed_password="hash-2"))
        with pytest.raises(IntegrityError):
            db.commit()


@pytest.mark.parametrize("missing", ["email", "hashed_password"])
def test_database_requires_email_and_password_hash(session_factory, missing):
    values = {"email": "alice@example.com", "hashed_password": "fake-hash"}
    del values[missing]

    with session_factory() as db:
        db.add(User(**values))
        with pytest.raises(IntegrityError):
            db.commit()
