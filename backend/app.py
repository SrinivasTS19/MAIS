"""SHIKSHANA / MAIS backend: Flask + SQLite.

Run from the project folder:   py backend/app.py
Then open http://127.0.0.1:5000  (Flask serves the web pages and the API from the same address).
"""
import logging
import pathlib

from flask import Flask, abort, jsonify, request, send_from_directory
import sqlite3
from werkzeug.exceptions import HTTPException

from config import Config
from errors import ApiError

FRONTEND_DIR = pathlib.Path(__file__).resolve().parent.parent
PUBLIC_DIRS = {"css", "js"}          # only these folders and top-level .html files are served; backend/ never is


def create_app(repo=None, config=None):
    app = Flask(__name__, static_folder=None)
    app.config.from_object(Config)
    if config:
        app.config.update(config)

    if repo is None:
        from repository import SQLiteRepo
        repo = SQLiteRepo(app.config["DATABASE_PATH"])
        try:
            repo.ping()
        except sqlite3.Error as exc:
            raise RuntimeError(f"Could not open the SQLite database at {app.config['DATABASE_PATH']}.") from exc
    app.extensions["repo"] = repo

    from modules.users import bp as users_bp
    from modules.exams import bp as exams_bp
    from modules.registrations import bp as registrations_bp
    from modules.academic import bp as academic_bp
    from modules.administration import bp as administration_bp
    from modules.teaching import bp as teaching_bp
    for blueprint in (users_bp, exams_bp, registrations_bp, academic_bp, administration_bp, teaching_bp):
        app.register_blueprint(blueprint)

    @app.before_request
    def require_ajax_header():
        # CSRF defence: browsers cannot add this header to a cross-site form post, and cross-site fetch() is blocked.
        if request.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
            if request.headers.get("X-Requested-With") != "shikshana":
                raise ApiError("Missing X-Requested-With header.", 400)

    @app.after_request
    def headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/api/health")
    def health():
        app.extensions["repo"].ping()
        return jsonify(status="ok", database="connected")

    @app.errorhandler(ApiError)
    def api_error(err):
        return jsonify(error=err.message), err.status

    @app.errorhandler(Exception)
    def unexpected(err):
        if isinstance(err, HTTPException):
            if request.path.startswith("/api/"):
                return jsonify(error=err.description), err.code
            return err
        app.logger.exception("Unhandled error")
        if request.path.startswith("/api/"):
            return jsonify(error="Something went wrong on the server."), 500   # no internal details leak
        return "Server error", 500

    @app.get("/")
    def home():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.get("/<path:filename>")
    def pages(filename):
        parts = filename.split("/")
        is_page = len(parts) == 1 and filename.endswith(".html")
        is_asset = parts[0] in PUBLIC_DIRS and filename.endswith((".js", ".css"))
        if not (is_page or is_asset):
            abort(404)
        return send_from_directory(FRONTEND_DIR, filename)

    return app


if __name__ == "__main__":
    import os
    logging.basicConfig(level=logging.INFO)
    create_app().run(host="127.0.0.1", port=5000, debug=os.environ.get("FLASK_DEBUG") == "1")
