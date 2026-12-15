"""Administrative account and attendance management endpoints."""
import re
from datetime import date

from flask import Blueprint, g, jsonify, request
from werkzeug.security import generate_password_hash

from errors import ApiError, RuleViolation
from modules.users import login_required, repo, roles_required
from password_policy import DEFAULT_PASSWORDS

bp = Blueprint("administration", __name__, url_prefix="/api/admin")

FACULTIES = ("Informatics", "Mechanics", "Economics", "Electrical")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TERM_RE = re.compile(r"^\d{4}/\d{4} Semester ([1-4])$")
WORK_STATUSES = ("PRESENT", "ABSENT", "LEAVE")
CLASS_STATUSES = ("PRESENT", "ABSENT", "CANCELLED")


def _positive_id(data, key, label):
    value = data.get(key)
    if isinstance(value, bool):
        raise ApiError(f"{label} must be a positive integer.", 400)
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ApiError(f"{label} must be a positive integer.", 400)
    if number <= 0 or str(number) != str(value).strip():
        raise ApiError(f"{label} must be a positive integer.", 400)
    return number


def _date(data, key, label):
    value = str(data.get(key, "")).strip()
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ApiError(f"{label} must be a valid date.", 400)


@bp.post("/accounts")
@roles_required("ADMINISTRATIVE_STAFF")
def create_account():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("An account object is required.", 400)
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    role = str(data.get("role", "")).strip().upper()
    faculty = str(data.get("faculty", "")).strip()
    if not name or len(name) > 120:
        raise ApiError("Name is required (up to 120 characters).", 400)
    if len(email) > 255 or not EMAIL_RE.fullmatch(email):
        raise ApiError("Enter a valid e-mail address.", 400)
    if role not in ("STUDENT", "LECTURER"):
        raise ApiError("Only student and lecturer accounts can be created here.", 400)
    if faculty not in FACULTIES:
        raise ApiError("Select a valid faculty.", 400)
    enrollment_year = None
    if role == "STUDENT":
        year_value = data.get("enrollmentYear")
        if isinstance(year_value, bool) or not re.fullmatch(r"\d{4}", str(year_value or "")):
            raise ApiError("Enter a valid student enrollment year.", 400)
        enrollment_year = int(year_value)
        if not 2000 <= enrollment_year <= 2099:
            raise ApiError("Enrollment year must be between 2000 and 2099.", 400)

    temporary_password = DEFAULT_PASSWORDS[role]
    user = repo().create_account(
        name, email, role, faculty, generate_password_hash(temporary_password), enrollment_year
    )
    return jsonify(user=user, temporaryPassword=temporary_password), 201


@bp.put("/accounts/<int:user_id>")
@roles_required("ADMINISTRATIVE_STAFF")
def update_account(user_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("An account object is required.", 400)
    existing = repo().get_user(user_id)
    if not existing or existing["role"] not in ("STUDENT", "LECTURER"):
        raise ApiError("Student or lecturer account not found.", 404)

    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    if not name or len(name) > 120:
        raise ApiError("Name is required (up to 120 characters).", 400)
    if len(email) > 255 or not EMAIL_RE.fullmatch(email):
        raise ApiError("Enter a valid e-mail address.", 400)

    try:
        user = repo().update_account(user_id, name, email)
    except RuleViolation as exc:
        raise ApiError(str(exc), 409) from exc
    if not user:
        raise ApiError("Student or lecturer account not found.", 404)
    return jsonify(user=user)


@bp.post("/accounts/<int:user_id>/reset-password")
@roles_required("ADMINISTRATIVE_STAFF")
def reset_account_password(user_id):
    user = repo().get_user(user_id)
    if not user or user["role"] not in ("STUDENT", "LECTURER", "FACULTY_MEMBER"):
        raise ApiError("Student or lecturer account not found.", 404)
    if user["status"] != "ACTIVE":
        raise ApiError("Reactivate the account before resetting its password.", 409)

    temporary_password = DEFAULT_PASSWORDS[user["role"]]
    if not repo().set_temporary_password(user_id, generate_password_hash(temporary_password)):
        raise ApiError("The account is no longer active or eligible for a password reset.", 409)
    return jsonify(
        user={
            "userId": user["userId"], "universityId": user["universityId"],
            "name": user["name"], "email": user["email"], "role": user["role"],
            "faculty": user["faculty"], "mustChangePassword": True,
        },
        temporaryPassword=temporary_password,
    )


@bp.delete("/accounts/<int:user_id>")
@roles_required("ADMINISTRATIVE_STAFF")
def deactivate_account(user_id):
    if not repo().deactivate_account(user_id):
        raise ApiError("Student or lecturer account not found.", 404)
    return jsonify(message="Account deactivated.")


@bp.get("/lecturers")
@roles_required("ADMINISTRATIVE_STAFF")
def course_lecturers():
    return jsonify(**repo().list_course_lecturers())


@bp.post("/lecturers/provision")
@roles_required("ADMINISTRATIVE_STAFF")
def provision_course_lecturers():
    temporary_password = DEFAULT_PASSWORDS["LECTURER"]
    try:
        accounts = repo().provision_course_lecturers(generate_password_hash(temporary_password))
    except RuleViolation as exc:
        raise ApiError(str(exc), 409) from exc
    return jsonify(accounts=accounts, temporaryPassword=temporary_password), 201


@bp.get("/attendance")
@roles_required("ADMINISTRATIVE_STAFF")
def attendance_records():
    return jsonify(**repo().list_admin_attendance())


@bp.post("/attendance/student")
@roles_required("ADMINISTRATIVE_STAFF")
def save_student_attendance():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("A student attendance record is required.", 400)
    student_id = _positive_id(data, "studentId", "Student")
    course_code = str(data.get("courseCode", "")).strip()
    term = str(data.get("term", "")).strip()
    term_match = TERM_RE.fullmatch(term)
    if not course_code or len(course_code) > 30 or not term_match:
        raise ApiError("Provide a course and academic term such as '2026/2027 Semester 2'.", 400)
    attended = data.get("attended")
    total = data.get("total")
    if (isinstance(attended, bool) or not isinstance(attended, int) or
            isinstance(total, bool) or not isinstance(total, int) or
            total < 1 or attended < 0 or attended > total):
        raise ApiError("Attendance must be whole numbers with 0 ≤ attended ≤ total and total ≥ 1.", 400)
    if not repo().save_student_attendance(student_id, course_code, term, attended, total):
        raise ApiError("The selected student and course must belong to the same faculty and semester.", 400)
    return jsonify(message="Student attendance saved.")


@bp.post("/attendance/lecturer-workday")
@roles_required("ADMINISTRATIVE_STAFF")
def save_lecturer_workday_attendance():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("A lecturer workday attendance record is required.", 400)
    lecturer_id = _positive_id(data, "lecturerId", "Lecturer")
    work_date = _date(data, "date", "Work date")
    status = str(data.get("status", "")).strip().upper()
    notes = str(data.get("notes", "")).strip()
    if status not in WORK_STATUSES:
        raise ApiError("Workday status must be Present, Absent or Leave.", 400)
    if len(notes) > 500:
        raise ApiError("Notes must be 500 characters or fewer.", 400)
    if not repo().save_lecturer_work_attendance(lecturer_id, work_date, status, notes, g.user["userId"]):
        raise ApiError("Select an active lecturer account.", 400)
    return jsonify(message="Lecturer workday attendance saved.")


@bp.post("/attendance/lecturer-class")
@roles_required("ADMINISTRATIVE_STAFF")
def save_lecturer_class_attendance():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("A lecturer class attendance record is required.", 400)
    lecturer_id = _positive_id(data, "lecturerId", "Lecturer")
    class_id = _positive_id(data, "classId", "Timetable class")
    class_date = _date(data, "date", "Class date")
    status = str(data.get("status", "")).strip().upper()
    if status not in CLASS_STATUSES:
        raise ApiError("Class status must be Present, Absent or Cancelled.", 400)
    if not repo().save_lecturer_class_attendance(
            lecturer_id, class_id, class_date, status, g.user["userId"]):
        raise ApiError("The lecturer and scheduled class must belong to the same faculty.", 400)
    return jsonify(message="Lecturer class attendance saved.")
