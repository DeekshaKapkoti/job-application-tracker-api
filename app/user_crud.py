from pydantic import TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import User
from .schemas import NormalizedEmail, UserCreate
from .security import hash_password, verify_password

_email_adapter = TypeAdapter(NormalizedEmail)

# Checked when an email is unknown, so that login takes about as long as for a
# real account. Otherwise a fast answer would reveal which emails are registered.
_DUMMY_HASH = hash_password("not a real account")


def create_user(db: Session, user: UserCreate) -> User | None:
    """Save a new user, or return None if the email is already registered."""
    db_user = User(
        email=user.email,
        hashed_password=hash_password(user.password.get_secret_value()),
    )
    db.add(db_user)

    # Let the unique email rule decide. Checking first and saving afterwards
    # could let two requests with the same email through at the same moment.
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return None

    db.refresh(db_user)
    return db_user


def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.query(User).filter(User.id == user_id).first()


def normalize_email(email: str) -> str | None:
    """Clean an email the same way as registration does, or return None if invalid."""
    try:
        return _email_adapter.validate_python(email)
    except ValidationError:
        return None


def get_user_by_email(db: Session, email: str) -> User | None:
    normalized = normalize_email(email)
    if normalized is None:
        return None
    return db.query(User).filter(User.email == normalized).first()


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Return the user if the email and password are correct, otherwise None."""
    user = get_user_by_email(db, email)
    stored_hash = user.hashed_password if user else _DUMMY_HASH
    password_is_correct = verify_password(password, stored_hash)
    return user if user and password_is_correct else None
