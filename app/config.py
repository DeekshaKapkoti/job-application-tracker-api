"""Settings read from environment variables, or from a private .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

# Variables that are already set take priority over the .env file.
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

# The default is an SQLite file in the folder the app is started from.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./job_tracker.db")

MIN_SECRET_KEY_LENGTH = 32


def get_secret_key() -> str:
    """Return the key that signs tokens, or stop the app if it is missing or weak."""
    secret_key = os.getenv("SECRET_KEY", "").strip()
    if len(secret_key) < MIN_SECRET_KEY_LENGTH:
        raise RuntimeError(
            f"SECRET_KEY must be set to at least {MIN_SECRET_KEY_LENGTH} characters. "
            "See .env.example for how to create one."
        )
    return secret_key
