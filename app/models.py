from sqlalchemy import Column, Date, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import relationship

from .database import Base, UTCDateTime


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    # unique=True lets the database itself refuse a second account with the same email.
    email = Column(String(254), nullable=False, unique=True, index=True)
    # Only the Argon2 hash is stored, never the password.
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(UTCDateTime, server_default=func.now(), nullable=False)


class LoginAttempt(Base):
    """A recent login that failed or is still being checked. See login_limiter.py."""

    __tablename__ = "login_attempts"

    id = Column(Integer, primary_key=True)
    # Scrambled codes, not real emails or network addresses.
    account_key = Column(String(64), nullable=False, index=True)
    address_key = Column(String(64), nullable=True, index=True)
    created_at = Column(UTCDateTime, nullable=False, index=True)


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    # Every application belongs to one user. Interviews get their owner through it.
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    company_name = Column(String(120), nullable=False, index=True)
    job_title = Column(String(120), nullable=False, index=True)
    application_date = Column(Date, nullable=False)
    status = Column(String(30), nullable=False, default="applied", index=True)
    interview_round = Column(Integer, nullable=False, default=0)
    notes = Column(Text, nullable=True)
    result = Column(String(100), nullable=True, default="pending")

    # Automatically set timestamps for record creation and updates.
    created_at = Column(UTCDateTime, server_default=func.now(), nullable=False)
    updated_at = Column(
        UTCDateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Deleting an application also deletes its interviews.
    interviews = relationship(
        "Interview",
        back_populates="application",
        cascade="all, delete-orphan",
    )


# "Interview" above is looked up by name, so its module must always be loaded too.
from . import interview_models  # noqa: E402,F401
