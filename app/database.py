import time
from datetime import timezone

from sqlalchemy import DateTime, create_engine, event
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.types import TypeDecorator

from .config import DATABASE_URL


def make_engine(url: str, **options):
    """Create a SQLAlchemy engine, with the extra settings SQLite needs."""
    if not url.startswith("sqlite"):
        return create_engine(url, **options)

    # check_same_thread=False is required for SQLite with FastAPI request handling.
    new_engine = create_engine(url, connect_args={"check_same_thread": False}, **options)

    # SQLite ignores foreign keys unless they are turned on for every connection.
    @event.listens_for(new_engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return new_engine


engine = make_engine(DATABASE_URL)

# Session factory used by each API request.
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# Base class for all ORM models.
Base = declarative_base()


def create_tables(attempts: int = 10) -> None:
    """Create any missing tables.

    When several server processes start together, another one may create a table
    first. The error is then harmless, so look again and create what is left.
    """
    for attempts_left in reversed(range(attempts)):
        try:
            Base.metadata.create_all(bind=engine)
            return
        except DBAPIError:
            if attempts_left == 0:
                raise
            time.sleep(0.1)


class UTCDateTime(TypeDecorator):
    """A date and time that is saved in UTC and always read back labelled as UTC.

    SQLite cannot store a time zone, so the label is added again when reading.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        """Runs when saving a value to the database."""
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("a time zone is required")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        """Runs when reading a value from the database."""
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


def get_db():
    """Provide a database session and close it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
