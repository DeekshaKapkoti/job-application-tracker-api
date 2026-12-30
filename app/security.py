"""Password hashing and login tokens. Passwords are never stored, logged or returned."""

from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from .config import get_secret_key
from .schemas import MAX_DB_INTEGER

ALGORITHM = "HS256"
ACCESS_TOKEN_LIFETIME = timedelta(minutes=30)

# Read once at startup, so the app refuses to start without a good key.
SECRET_KEY = get_secret_key()

# Argon2 with the library's recommended settings.
_password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Return a one-way hash that is safe to store in the database."""
    return _password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Return True if the password matches the stored hash."""
    return _password_hash.verify(password, hashed_password)


def create_access_token(user_id: int) -> str:
    """Return a signed token that identifies the user for 30 minutes."""
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),  # subject: who the token is for
        "iat": now,  # issued at
        "exp": now + ACCESS_TOKEN_LIFETIME,  # expires at
    }
    return jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)


def read_access_token(token: str) -> int | None:
    """Return the user ID from a token, or None if the token cannot be trusted."""
    try:
        # Checks the signature and expiry. Fixing the algorithm here stops an
        # attacker from choosing a weaker one, such as "none".
        claims = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "iat", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
    return user_id if 1 <= user_id <= MAX_DB_INTEGER else None
