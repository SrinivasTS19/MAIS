"""Lecturer course tools and student-facing course work."""
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, g, jsonify, request

from errors import ApiError
from modules.users import login_required, repo, roles_required

bp = Blueprint("teaching", __name__, url_prefix="/api")
CURRENT_TERM = "2026/2027 Semester 2"
ATTENDANCE_STATUSES = ("PRESENT", "ABSENT")


def _body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("A JSON object is required.", 400)
    return data


def _positive_id(value, label):
    if isinstance(value, bool):
        raise ApiError(f"{label} must be a positive whole number.", 400)
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ApiError(f"{label} must be a positive whole number.", 400)
    if number <= 0 or str(number) != str(value).strip():
        raise ApiError(f"{label} must be a positive whole number.", 400)
    return number


def _mark_value(value, label):
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ApiError(f"{label} must be a number from 0 to 100.", 400)
    if not number.is_finite() or not 0 <= number <= 100:
        raise ApiError(f"{label} must be a number from 0 to 100.", 400)
    return number


def _course(course_code, writable=False):
    if not course_code or len(course_code) > 30:
        raise ApiError("A valid course is required.", 400)
    course = repo().get_lecturer_course(g.user["userId"], course_code)
    if not course:
        raise ApiError("This course is not assigned to your lecturer account.", 404)
    if writable and course["semester"] != 2:
        raise ApiError("Only current Semester 2 courses can be updated.", 409)
    return course


@bp.get("/teaching/courses")
@roles_required("LECTURER")
def lecturer_courses():
    return jsonify(courses=repo().list_lecturer_courses(g.user["userId"]))


@bp.get("/teaching/courses/<course_code>")
@roles_required("LECTURER")
def lecturer_course(course_code):
    course = _course(course_code)
    return jsonify(course=course, **repo().list_lecturer_course_details(g.user["userId"], course_code))


@bp.post("/teaching/courses/<course_code>/marks")
@roles_required("LECTURER")
def save_internal_mark(course_code):
    _course(course_code, writable=True)
    data = _body()
    student_id = _positive_id(data.get("studentId"), "Student")
    test_number = _positive_id(data.get("testNumber"), "Credit test")
    if test_number not in (1, 2, 3):
        raise ApiError("Credit test must be 1, 2 or 3.", 400)
    test_score = _mark_value(data.get("testScore"), "Test score")
    if test_score > 10:
        raise ApiError("Each credit test score must be between 0 and 10.", 400)
    if not repo().save_course_credit_score(
        g.user["userId"], course_code, student_id, f"Credit Test {test_number}", test_score, CURRENT_TERM
    ):
        raise ApiError("Student is not enrolled in this course.", 400)
    return jsonify(message=f"Credit Test {test_number} saved.")


@bp.post("/teaching/courses/<course_code>/attendance")
@roles_required("LECTURER")
def save_class_attendance(course_code):
    _course(course_code, writable=True)
    data = _body()
    date_value = str(data.get("date", "")).strip()
    try:
        attendance_date = date.fromisoformat(date_value)
    except ValueError:
        raise ApiError("Attendance date must be a valid ISO date.", 400)
    if attendance_date > date.today():
        raise ApiError("Attendance cannot be recorded for a future date.", 400)
    records = data.get("records")
    if not isinstance(records, list) or not records or len(records) > 200:
        raise ApiError("Provide attendance for at least one student (up to 200).", 400)
    seen = set()
    cleaned = []
    for record in records:
        if not isinstance(record, dict):
            raise ApiError("Each attendance entry must contain a student and status.", 400)
        student_id = _positive_id(record.get("studentId"), "Student")
        status = str(record.get("status", "")).strip().upper()
        if status not in ATTENDANCE_STATUSES:
            raise ApiError("Attendance status must be Present or Absent.", 400)
        if student_id in seen:
            raise ApiError("A student can appear only once in an attendance submission.", 400)
        seen.add(student_id)
        cleaned.append({"studentId": student_id, "status": status})
    if not repo().save_course_class_attendance(g.user["userId"], course_code, attendance_date, cleaned):
        raise ApiError("Attendance contains students outside this course roster.", 400)
    return jsonify(message="Class attendance saved.", students=len(cleaned))


@bp.post("/teaching/courses/<course_code>/assignments")
@roles_required("LECTURER")
def create_assignment(course_code):
    _course(course_code, writable=True)
    data = _body()
    title = str(data.get("title", "")).strip()
    instructions = str(data.get("instructions", "")).strip()
    if not title or len(title) > 160:
        raise ApiError("Assignment title is required (up to 160 characters).", 400)
    if len(instructions) > 5000:
        raise ApiError("Assignment instructions must be 5000 characters or fewer.", 400)
    try:
        due_date = date.fromisoformat(str(data.get("dueDate", "")).strip())
    except ValueError:
        raise ApiError("Assignment due date must be a valid ISO date.", 400)
    if due_date < date.today():
        raise ApiError("Assignment due date cannot be in the past.", 400)
    max_points = _mark_value(data.get("maxPoints"), "Maximum points")
    if max_points == 0:
        raise ApiError("Maximum points must be greater than zero.", 400)
    assignment_id = repo().create_course_assignment(
        g.user["userId"], course_code, title, instructions, due_date, max_points
    )
    if not assignment_id:
        raise ApiError("This course is no longer available for assignments.", 409)
    return jsonify(assignmentId=assignment_id), 201


@bp.post("/teaching/courses/<course_code>/announcements")
@roles_required("LECTURER")
def create_announcement(course_code):
    _course(course_code, writable=True)
    data = _body()
    title = str(data.get("title", "")).strip()
    message = str(data.get("message", "")).strip()
    if not title or len(title) > 160:
        raise ApiError("Announcement title is required (up to 160 characters).", 400)
    if not message or len(message) > 5000:
        raise ApiError("Announcement message is required (up to 5000 characters).", 400)
    announcement_id = repo().create_course_announcement(
        g.user["userId"], course_code, title, message
    )
    if not announcement_id:
        raise ApiError("This course is no longer available for announcements.", 409)
    return jsonify(announcementId=announcement_id), 201


@bp.get("/learning")
@roles_required("STUDENT")
def student_learning():
    return jsonify(**repo().list_student_learning(g.user["userId"]))
