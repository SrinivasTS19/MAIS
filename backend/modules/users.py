"""USERS module: sign-in, sign-out, current user, user list, and the access-control decorators."""
from functools import wraps

from flask import Blueprint, current_app, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from errors import ApiError
from password_policy import is_valid_new_password

bp = Blueprint("users", __name__, url_prefix="/api")

STAFF_ROLES = ("LECTURER", "ADMINISTRATIVE_STAFF", "FACULTY_MEMBER")   # everyone except students
USER_ROLES = ("STUDENT",) + STAFF_ROLES
FACULTIES = ("Informatics", "Mechanics", "Economics", "Electrical", "Administration")
_DUMMY_HASH = generate_password_hash("not-a-real-password")           # keeps timing similar for unknown e-mails


def repo():
    return current_app.extensions["repo"]


def public_user(u):
    return {k: u[k] for k in (
        "userId", "universityId", "name", "email", "role", "status", "faculty", "enrollmentYear",
        "mustChangePassword",
    )}


def _current_user():
    uid = session.get("uid")
    if not uid:
        return None
    user = repo().get_user(uid)
    if not user or user["status"] != "ACTIVE":      # a suspended account loses access immediately
        session.clear()
        return None
    return user


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        user = _current_user()
        if not user:
            raise ApiError("Please sign in.", 401)
        if user["mustChangePassword"] and request.endpoint != "users.change_password":
            raise ApiError("You must change your password before continuing.", 403)
        g.user = user
        return view(*args, **kwargs)
    return wrapper


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(*args, **kwargs):
            if g.user["role"] not in roles:
                raise ApiError("Your account is not allowed to do this.", 403)
            return view(*args, **kwargs)
        return wrapper
    return decorator


def _password_ok(stored_hash, password):
    try:
        return check_password_hash(stored_hash, password)
    except ValueError:                              # e.g. the REPLACE_WITH_REAL_PASSWORD_HASH placeholder
        return False


@bp.post("/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    login_id = str(data.get("loginId", data.get("email", ""))).strip()
    password = str(data.get("password", ""))
    role = str(data.get("role", "")).strip().upper()
    faculty = str(data.get("faculty", "")).strip()
    if not login_id or not password or len(login_id) > 255 or len(password) > 200:
        raise ApiError("Enter your login ID or e-mail and password.", 400)
    if (role and (role not in USER_ROLES or faculty not in FACULTIES)) or (faculty and faculty not in FACULTIES):
        raise ApiError("Select a valid account type and faculty.", 400)
    if role and ((role == "ADMINISTRATIVE_STAFF") != (faculty == "Administration")):
        raise ApiError("Select the faculty assigned to your account.", 400)
    user = repo().get_user_by_login(login_id)
    ok = _password_ok(user["passwordHash"] if user else _DUMMY_HASH, password)
    if not user or not ok or user["status"] != "ACTIVE" or (role and (user["role"] != role or user["faculty"] != faculty)):
        raise ApiError("Incorrect login ID, password, account type or faculty.", 401)
    session.clear()
    session["uid"] = user["userId"]
    session.permanent = True
    return jsonify(user=public_user(user))


@bp.post("/auth/logout")
def logout():
    session.clear()
    return jsonify(message="Signed out.")


@bp.get("/auth/me")
@login_required
def me():
    return jsonify(user=public_user(g.user))


@bp.post("/auth/forgot-password")
def forgot_password():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    university_id = str(data.get("universityId", "")).strip()
    new_password = str(data.get("newPassword", ""))
    confirm_password = str(data.get("confirmPassword", ""))

    if not email or not university_id or not new_password or not confirm_password:
        raise ApiError("Enter your e-mail, university ID and new password.", 400)
    if len(email) > 255 or len(university_id) > 100 or len(new_password) > 200:
        raise ApiError("The submitted account or password is too long.", 400)
    if not is_valid_new_password(new_password):
        raise ApiError("New password must be exactly 8 letters and numbers, including at least one of each.", 400)
    if new_password != confirm_password:
        raise ApiError("New password and confirmation do not match.", 400)

    user = repo().get_user_by_email(email)
    if (not user or user["role"] != "STUDENT" or user["status"] != "ACTIVE"
            or str(user["universityId"]).strip().lower() != university_id.lower()):
        raise ApiError("E-mail and university ID do not match an active student account.", 401)
    if _password_ok(user["passwordHash"], new_password):
        raise ApiError("New password must be different from the current password.", 400)

    repo().update_password(user["userId"], generate_password_hash(new_password))
    return jsonify(message="Password reset successfully.")


@bp.post("/auth/change-password")
@login_required
def change_password():
    data = request.get_json(silent=True) or {}
    current_password = str(data.get("currentPassword", ""))
    new_password = str(data.get("newPassword", ""))
    confirm_password = str(data.get("confirmPassword", ""))

    if not current_password or not new_password or not confirm_password:
        raise ApiError("Enter your current password and a new password.", 400)
    if len(current_password) > 200 or len(new_password) > 200:
        raise ApiError("Passwords must be 200 characters or fewer.", 400)
    if not is_valid_new_password(new_password):
        raise ApiError("New password must be exactly 8 letters and numbers, including at least one of each.", 400)
    if new_password != confirm_password:
        raise ApiError("New password and confirmation do not match.", 400)

    stored_hash = repo().get_password_hash(g.user["userId"])
    if not stored_hash or not _password_ok(stored_hash, current_password):
        raise ApiError("Current password is incorrect.", 401)
    if _password_ok(stored_hash, new_password):
        raise ApiError("New password must be different from the current password.", 400)

    repo().update_password(g.user["userId"], generate_password_hash(new_password))
    return jsonify(message="Password changed successfully.")


@bp.get("/users")
@roles_required(*STAFF_ROLES)
def list_users():
    if g.user["role"] == "LECTURER":
        users = repo().list_users(faculty=g.user["faculty"], role="STUDENT")
    else:
        users = repo().list_users()
    return jsonify(users=[public_user(u) for u in users])
