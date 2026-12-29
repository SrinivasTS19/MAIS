"""Vercel serverless WSGI entrypoint for SHIKSHANA (Flask + bundled synthetic SQLite)."""
import pathlib
import sys

BACKEND_DIR = pathlib.Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402


class _RestoreVercelPathMiddleware:
    """Restore the original request path if Vercel rewrites PATH_INFO to /api/index(.py)."""

    _ENTRYPOINT_PATHS = {"/api/index", "/api/index.py"}

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        path_info = environ.get("PATH_INFO", "")
        if path_info in self._ENTRYPOINT_PATHS:
            original = (
                environ.get("HTTP_X_VERCEL_ORIGINAL_PATH")
                or environ.get("HTTP_X_MATCHED_PATH")
                or ""
            )
            if original:
                path_only, _, query = original.partition("?")
                if path_only and path_only not in self._ENTRYPOINT_PATHS:
                    environ["PATH_INFO"] = path_only
                    if query and not environ.get("QUERY_STRING"):
                        environ["QUERY_STRING"] = query
        return self.wsgi_app(environ, start_response)


app = create_app()
app.wsgi_app = _RestoreVercelPathMiddleware(app.wsgi_app)
