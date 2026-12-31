"""Slows down password guessing by limiting failed logins.

Attempts are kept in the database, so the limit is shared by all server
processes and survives a restart.
"""

import hashlib
import hmac
import ipaddress
import math
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .models import LoginAttempt
from .security import SECRET_KEY
from .user_crud import normalize_email

WINDOW = timedelta(minutes=15)
MAX_FAILURES_PER_ACCOUNT = 5  # for one email from one network address
MAX_FAILURES_PER_ADDRESS = 20  # for all emails from one network address


class TooManyAttempts(Exception):
    def __init__(self, retry_after: int):
        self.retry_after = retry_after  # seconds


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _scramble(value: str) -> str:
    """Return a code that can be compared but does not reveal the email or address."""
    return hmac.new(SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


def _group_address(address: str | None) -> str | None:
    """Treat an IPv6 /64 block as one address, because one person controls all of it."""
    try:
        ip = ipaddress.ip_address(address or "")
    except ValueError:
        return address or None
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if ip.version == 6:
        return str(ipaddress.ip_network((int(ip), 64), strict=False))
    return str(ip)


def _account_key(email: str, address: str | None) -> str:
    # Same cleaning as login, so other spellings of an email do not get extra tries.
    account = normalize_email(email) or email
    return _scramble(f"account|{_group_address(address)}|{account}")


def start_attempt(db: Session, email: str, address: str | None) -> None:
    """Record a login attempt, or raise TooManyAttempts if the limit is reached.

    This runs before the password is checked. Counting afterwards would let many
    guesses sent at the same moment through.
    """
    now = _now()
    cutoff = now - WINDOW
    account_key = _account_key(email, address)
    group = _group_address(address)
    # Without a known address, a shared limit would let one person block everyone.
    address_key = _scramble(f"address|{group}") if group else None

    db.query(LoginAttempt).filter(LoginAttempt.created_at <= cutoff).delete()
    attempt = LoginAttempt(account_key=account_key, address_key=address_key, created_at=now)
    db.add(attempt)
    db.flush()
    attempt_id = attempt.id
    db.commit()

    limits = [(LoginAttempt.account_key, account_key, MAX_FAILURES_PER_ACCOUNT)]
    if address_key:
        limits.append((LoginAttempt.address_key, address_key, MAX_FAILURES_PER_ADDRESS))

    retry_after = 0
    for column, key, limit in limits:
        earlier = (
            db.query(LoginAttempt.created_at)
            .filter(column == key, LoginAttempt.id < attempt_id)
            .order_by(LoginAttempt.id.desc())
            .limit(limit)
            .all()
        )
        if len(earlier) == limit:
            # A new try is allowed once the oldest of these leaves the window.
            wait = earlier[-1].created_at + WINDOW - now
            retry_after = max(retry_after, math.ceil(wait.total_seconds()), 1)

    if retry_after:
        # Refused attempts are not counted, so retrying does not extend the wait.
        db.query(LoginAttempt).filter(LoginAttempt.id == attempt_id).delete()
        db.commit()
        raise TooManyAttempts(retry_after)


def clear_attempts(db: Session, email: str, address: str | None) -> None:
    """Forget the failures for this email and address after a successful login.

    Failures for other emails stay, so logging in to your own account does not
    reset the limit for guessing other people's passwords.
    """
    key = _account_key(email, address)
    db.query(LoginAttempt).filter(LoginAttempt.account_key == key).delete()
    db.commit()
