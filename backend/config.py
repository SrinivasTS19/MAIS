"""Settings read from environment variables with synthetic internal-eval defaults."""
import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parents[1]
IS_VERCEL = bool(os.environ.get("VERCEL"))
if not IS_VERCEL:
    load_dotenv(APP_DIR / ".env")

SEED_DATABASE_PATH = APP_DIR / "data" / "shikshana.sqlite3"
_COOKIE_SECURE_ENV = os.environ.get("COOKIE_SECURE")


class Config:
    SEED_DATABASE_PATH = SEED_DATABASE_PATH
    SEED_DATABASE_ON_START = IS_VERCEL
    DATABASE_PATH = Path(
        os.environ.get(
            "DATABASE_PATH",
            "/tmp/shikshana.sqlite3" if IS_VERCEL else SEED_DATABASE_PATH,
        )
    )
    # Fixed fallback key keeps Flask sessions valid across Vercel serverless cold starts
    # for this synthetic internal-eval deployment; override via SECRET_KEY if desired.
    SECRET_KEY = os.environ.get("SECRET_KEY") or "shikshana-internal-eval-demo-secret-key-2026"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        _COOKIE_SECURE_ENV == "1" if _COOKIE_SECURE_ENV is not None else IS_VERCEL
    )
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
