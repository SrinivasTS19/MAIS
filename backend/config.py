"""Settings read from environment variables (never hard-code passwords)."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parents[1]
load_dotenv(APP_DIR / ".env")


class Config:
    DATABASE_PATH = Path(os.environ.get("DATABASE_PATH", APP_DIR / "data" / "shikshana.sqlite3"))
    # Set SECRET_KEY in production. A random key only lasts until the server restarts.
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE") == "1"   # set to 1 when served over HTTPS
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
