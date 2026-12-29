"""Vercel serverless WSGI entrypoint for SHIKSHANA (Flask + bundled synthetic SQLite)."""
import pathlib
import sys

BACKEND_DIR = pathlib.Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402

app = create_app()
