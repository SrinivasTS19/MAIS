"""Attendance and timetable endpoints backed by SQLite."""
from flask import Blueprint, g, jsonify, request

from errors import ApiError
from modules.users import FACULTIES, STAFF_ROLES, login_required, repo, roles_required

bp = Blueprint("academic", __name__, url_prefix="/api")

CLASS_TYPES = ("Lecture", "Seminar", "Lab")


def _class_index(data, key, label):
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 4:
        raise ApiError(f"{label} must be a whole number from 0 to 4.", 400)
    return value


@bp.get("/attendance")
@roles_required("STUDENT")
def attendance():
    student_id = g.user["userId"]
    return jsonify(
        records=repo().list_attendance(student_id),
        courseAttendance=repo().list_student_class_attendance(student_id),
    )


@bp.get("/timetable")
@login_required
def timetable():
    faculty = None if g.user["role"] == "ADMINISTRATIVE_STAFF" else g.user["faculty"]
    return jsonify(classes=repo().list_timetable(faculty))


@bp.post("/timetable")
@roles_required(*STAFF_ROLES)
def create_timetable_class():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("A timetable class object is required.", 400)

    course_code = str(data.get("courseCode", "")).strip()
    if not course_code or len(course_code) > 30:
        raise ApiError("A valid course is required.", 400)
    faculty = str(data.get("faculty", "")).strip()
    if faculty and faculty not in FACULTIES:
        raise ApiError("Select a valid faculty.", 400)
    course = repo().get_course(course_code, faculty or None)
    if not course:
        raise ApiError("The selected course does not exist.", 400)
    if g.user["role"] != "ADMINISTRATIVE_STAFF" and course["faculty"] != g.user["faculty"]:
        raise ApiError("You can only schedule classes for your faculty.", 403)

    day = _class_index(data, "day", "Day")
    slot = _class_index(data, "slot", "Time slot")
    class_type = str(data.get("type", "")).strip()
    if class_type not in CLASS_TYPES:
        raise ApiError("Class type must be Lecture, Seminar or Lab.", 400)
    room = str(data.get("room", "")).strip()
    if not room or len(room) > 80:
        raise ApiError("Room is required (up to 80 characters).", 400)

    item = repo().create_timetable_class(
        course_code, day, slot, class_type, room, g.user["userId"], course["faculty"]
    )
    if not item:
        raise ApiError("The selected course no longer exists.", 409)
    return jsonify(classItem=item), 201


@bp.delete("/timetable/<int:class_id>")
@roles_required(*STAFF_ROLES)
def delete_timetable_class(class_id):
    faculty = None if g.user["role"] == "ADMINISTRATIVE_STAFF" else g.user["faculty"]
    if not repo().delete_timetable_class(class_id, faculty):
        raise ApiError("Timetable class not found.", 404)
    return jsonify(message="Timetable class removed.")
