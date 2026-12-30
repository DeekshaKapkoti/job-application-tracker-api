"""Password hashing. Passwords are never stored, logged or returned."""

from pwdlib import PasswordHash

# Argon2 with the library's recommended settings.
_password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Return a one-way hash that is safe to store in the database."""
    return _password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Return True if the password matches the stored hash."""
    return _password_hash.verify(password, hashed_password)
