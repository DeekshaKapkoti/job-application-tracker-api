from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import User
from .schemas import UserCreate
from .security import hash_password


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
