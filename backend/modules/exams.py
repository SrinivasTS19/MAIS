"""EXAMS module: everyone signed in can list exams; staff roles can create, cancel and reopen them."""
from datetime import datetime, timezone

from flask import Blueprint, g, jsonify, request

from errors import ApiError
from modules.users import STAFF_ROLES, login_required, repo, roles_required

bp = Blueprint("exams", __name__, url_prefix="/api/exams")


def _text(data, key, label, max_len):
    value = str(data.get(key, "")).strip()
    if not value or len(value) > max_len:
        raise ApiError(f"{label} is required (up to {max_len} characters).", 400)
    return value


def _when(data, key, label, required=True):
    raw = data.get(key)
    if raw in (None, ""):
        if required:
            raise ApiError(f"{label} is required.", 400)
        return None
    try:
        value = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        raise ApiError(f"{label} is not a valid date and time.", 400)
    if value.tzinfo is None:
        raise ApiError(f"{label} must include a time zone.", 400)
    return value


def validate_new_exam(data):
    now = datetime.now(timezone.utc)
    capacity = data.get("capacity")
    if isinstance(capacity, bool) or not isinstance(capacity, int) or not 1 <= capacity <= 1000:
        raise ApiError("Capacity must be a whole number from 1 to 1000.", 400)
    exam = {
        "name": _text(data, "name", "Exam name", 180),
        "courseCode": _text(data, "courseCode", "Course code", 30).upper(),
        "room": _text(data, "room", "Room", 80),
        "capacity": capacity,
        "dateTime": _when(data, "dateTime", "Exam date and time"),
        "registrationDeadline": _when(data, "registrationDeadline", "Registration deadline"),
    }
    exam["cancellationDeadline"] = _when(data, "cancellationDeadline", "Cancellation deadline", False) or exam["registrationDeadline"]
    if exam["dateTime"] <= now:
        raise ApiError("The exam must be in the future.", 400)
    if exam["registrationDeadline"] <= now:
        raise ApiError("The registration deadline must be in the future.", 400)
    if exam["registrationDeadline"] > exam["dateTime"] or exam["cancellationDeadline"] > exam["dateTime"]:
        raise ApiError("Deadlines must be on or before the exam.", 400)
    return exam


@bp.get("")
@login_required
def list_exams():
    if g.user["role"] == "STUDENT":
        exams = repo().list_exams(g.user["userId"], faculty=g.user["faculty"])
    elif g.user["role"] == "LECTURER":
        exams = repo().list_exams(lecturer_id=g.user["userId"])
    else:
        exams = repo().list_exams()
    return jsonify(exams=exams)


@bp.post("")
@roles_required(*STAFF_ROLES)
def create_exam():
    data = validate_new_exam(request.get_json(silent=True) or {})
    course = repo().get_course(data["courseCode"])
    if not course:
        raise ApiError("Select a valid course.", 400)
    data["courseCode"] = course["courseCode"]
    if (g.user["role"] == "LECTURER"
            and not repo().lecturer_teaches_course(g.user["userId"], data["courseCode"])):
        raise ApiError("You may only manage exam sessions for your assigned subjects.", 403)
    exam = repo().create_exam(data)
    return jsonify(exam=exam), 201


def _require_lecturer_course(exam_id):
    if (g.user["role"] == "LECTURER"
            and not repo().lecturer_owns_exam(g.user["userId"], exam_id)):
        raise ApiError("You may only manage exam sessions for your assigned subjects.", 403)


def _changed(exam):
    if exam is None:
        raise ApiError("Exam not found.", 404)
    return jsonify(exam=exam)


@bp.post("/<int:exam_id>/cancel")
@roles_required(*STAFF_ROLES)
def cancel_exam(exam_id):
    _require_lecturer_course(exam_id)
    return _changed(repo().cancel_exam(exam_id))


@bp.post("/<int:exam_id>/reopen")
@roles_required(*STAFF_ROLES)
def reopen_exam(exam_id):
    _require_lecturer_course(exam_id)
    return _changed(repo().reopen_exam(exam_id))
