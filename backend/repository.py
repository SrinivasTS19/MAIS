"""SQLite data layer. All SQL lives here; the modules in modules/ never write SQL.

Every method returns plain dicts with camelCase keys so the API and the tests share one shape.
"""
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
import re
import sqlite3

from errors import RuleViolation


def _iso(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


def _convert_timestamp(value):
    parsed = datetime.fromisoformat(value.decode("utf-8"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _convert_date(value):
    return date.fromisoformat(value.decode("utf-8"))


sqlite3.register_converter("TIMESTAMPTZ", _convert_timestamp)
sqlite3.register_converter("DATE", _convert_date)


def _sqlite_value(value):
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        else:
            value = value.astimezone(timezone.utc)
        return value.isoformat(timespec="milliseconds")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, bool):
        return int(value)
    return value


def _credit_test_summaries(roster, marks):
    test_indexes = {f"Credit Test {number}": number - 1 for number in (1, 2, 3)}
    scores_by_student = {}
    for mark in marks:
        test_index = test_indexes.get(mark["assessment"])
        if test_index is None or mark.get("maxScore") != 10:
            continue
        if mark["creditScore"] is None:
            continue
        score = Decimal(str(mark["creditScore"]))
        if not score.is_finite() or not 0 <= score <= 10:
            continue
        key = (mark["studentId"], mark["courseCode"], mark["term"])
        scores_by_student.setdefault(key, [None, None, None])[test_index] = score

    summaries = []
    for student in roster:
        key = (student["studentId"], student["courseCode"], student["academicTerm"])
        scores = scores_by_student.get(key, [None, None, None])
        completed_tests = sum(score is not None for score in scores)
        total = sum((score for score in scores if score is not None), Decimal(0))
        total_score = float(total) if completed_tests == 3 else None
        summary = {
            "studentId": student["studentId"],
            "courseCode": student["courseCode"],
            "testScores": [float(score) if score is not None else None for score in scores],
            "completedTests": completed_tests,
            "totalScore": total_score,
            "result": "PENDING" if total_score is None else "PASS" if total >= 16 else "FAIL",
        }
        for key_name in ("studentName", "universityId", "courseName"):
            if key_name in student:
                summary[key_name] = student[key_name]
        summaries.append(summary)
    return summaries


class SQLiteConnection:
    def __init__(self, path):
        self._connection = sqlite3.connect(
            path, timeout=30, detect_types=sqlite3.PARSE_DECLTYPES
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA busy_timeout = 30000")

    @staticmethod
    def _translate(sql):
        sql = re.sub(
            r"\bCURRENT_TIMESTAMP\b",
            "strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')",
            sql,
            flags=re.IGNORECASE,
        )
        return sql.replace("%s", "?")

    @staticmethod
    def _parameters(parameters):
        if isinstance(parameters, dict):
            return {key: _sqlite_value(value) for key, value in parameters.items()}
        if parameters is None:
            return ()
        return tuple(_sqlite_value(value) for value in parameters)

    def execute(self, sql, parameters=()):
        return self._connection.execute(self._translate(sql), self._parameters(parameters))

    def executemany(self, sql, parameters):
        rows = [self._parameters(row) for row in parameters]
        return self._connection.executemany(self._translate(sql), rows)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            if exc_type is None:
                self._connection.commit()
            else:
                self._connection.rollback()
        finally:
            self._connection.close()
        return False


def _lecturer_email(name, faculty):
    name_slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    faculty_slug = re.sub(r"[^a-z0-9]+", "-", faculty.lower()).strip("-")
    return f"{name_slug}.{faculty_slug}@lecturers.shikshana.edu"


def _exam(row):
    return {
        "id": row["exam_id"], "examCode": row["exam_code"], "name": row["exam_name"], "courseCode": row["course_code"],
        "dateTime": _iso(row["exam_date_time"]), "registrationDeadline": _iso(row["registration_deadline"]),
        "cancellationDeadline": _iso(row["cancellation_deadline"]), "room": row["room"], "capacity": row["capacity"],
        "status": row["exam_status"], "registered": row["registered_count"], "placesRemaining": row["places_remaining"],
        "canRegister": bool(row["can_register"]), "registeredByMe": bool(row["registered_by_me"]),
    }


EXAM_SELECT = """
SELECT a.exam_id, a.exam_code, a.exam_name, a.course_code, a.exam_date_time, a.registration_deadline,
       a.cancellation_deadline, a.room, a.capacity, a.exam_status, a.registered_count, a.places_remaining,
       (a.exam_status = 'SCHEDULED' AND CURRENT_TIMESTAMP <= a.registration_deadline
        AND CURRENT_TIMESTAMP < a.exam_date_time AND a.places_remaining > 0) AS can_register,
       EXISTS (SELECT 1 FROM registrations r
                WHERE r.exam_id = a.exam_id AND r.student_id = :sid
                  AND r.registration_status = 'ACTIVE') AS registered_by_me
FROM exam_availability a
"""


class SQLiteRepo:
    def __init__(self, database_path):
        self.path = Path(database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.initialize()

    def _connect(self):
        return SQLiteConnection(str(self.path))

    def initialize(self):
        schema_path = Path(__file__).with_name("sqlite_schema.sql")
        connection = sqlite3.connect(str(self.path))
        try:
            connection.executescript(schema_path.read_text(encoding="utf-8"))
        finally:
            connection.close()

    def ping(self):
        with self._connect() as conn:
            conn.execute("SELECT 1")

    # ───── users ─────
    @staticmethod
    def _user(row, with_hash=False):
        user = {"userId": row["user_id"], "universityId": row["university_id"], "name": row["full_name"],
                "email": row["email"], "role": row["user_role"], "status": row["account_status"],
                "faculty": row["faculty"], "enrollmentYear": row["enrollment_year"],
                "mustChangePassword": bool(row["must_change_password"])}
        if with_hash:
            user["passwordHash"] = row["password_hash"]
        return user

    _USER_COLS = ("user_id, university_id, full_name, email, password_hash, user_role, account_status, "
                  "faculty, enrollment_year, must_change_password")

    def get_user_by_email(self, email):
        with self._connect() as conn:
            row = conn.execute(f"SELECT {self._USER_COLS} FROM users WHERE lower(email) = lower(%s)", (email,)).fetchone()
        return self._user(row, True) if row else None

    def get_user_by_login(self, login_id):
        with self._connect() as conn:
            row = conn.execute(
                f"""SELECT {self._USER_COLS} FROM users
                     WHERE lower(email) = lower(%s) OR upper(university_id) = upper(%s)""",
                (login_id, login_id),
            ).fetchone()
        return self._user(row, True) if row else None

    def get_user(self, user_id):
        with self._connect() as conn:
            row = conn.execute(f"SELECT {self._USER_COLS} FROM users WHERE user_id = %s", (user_id,)).fetchone()
        return self._user(row) if row else None

    def get_password_hash(self, user_id):
        with self._connect() as conn:
            row = conn.execute("SELECT password_hash FROM users WHERE user_id = %s", (user_id,)).fetchone()
        return row["password_hash"] if row else None

    def update_password(self, user_id, password_hash):
        with self._connect() as conn:
            row = conn.execute(
                """UPDATE users SET password_hash = %s, must_change_password = FALSE
                    WHERE user_id = %s RETURNING user_id""",
                (password_hash, user_id),
            ).fetchone()
        return bool(row)

    def set_temporary_password(self, user_id, password_hash):
        with self._connect() as conn:
            row = conn.execute(
                """UPDATE users
                      SET password_hash = %s, must_change_password = TRUE
                    WHERE user_id = %s AND account_status = 'ACTIVE'
                        AND user_role IN ('STUDENT', 'LECTURER', 'FACULTY_MEMBER')
                    RETURNING user_id""",
                (password_hash, user_id),
            ).fetchone()
        return bool(row)

    def list_users(self, faculty=None, role=None):
        filters, params = [], []
        if faculty is not None:
            filters.append("faculty = %s")
            params.append(faculty)
        if role is not None:
            filters.append("user_role = %s")
            params.append(role)
        where = " WHERE " + " AND ".join(filters) if filters else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT {self._USER_COLS} FROM users{where} ORDER BY full_name", params
            ).fetchall()
        return [self._user(r) for r in rows]

    def create_account(self, name, email, role, faculty, password_hash, enrollment_year=None):
        if role == "STUDENT":
            prefix = {"Informatics": "IN", "Mechanics": "ME", "Economics": "EN", "Electrical": "EL"}[faculty]
            id_prefix = f"{prefix}{enrollment_year % 100:02d}-"
        else:
            id_prefix = "LEC-2026-"
        try:
            with self._connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                existing_ids = conn.execute(
                    "SELECT university_id FROM users WHERE university_id LIKE %s",
                    (id_prefix + "%",),
                ).fetchall()
                number = max(
                    (int(row["university_id"][len(id_prefix):])
                     for row in existing_ids
                     if row["university_id"][len(id_prefix):].isdigit()),
                    default=0,
                ) + 1
                university_id = f"{id_prefix}{number:03d}"
                row = conn.execute(
                    """INSERT INTO users
                         (university_id, full_name, email, password_hash, user_role, faculty,
                          enrollment_year, must_change_password)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                       RETURNING user_id, university_id, full_name, email, password_hash,
                                 user_role, account_status, faculty, enrollment_year, must_change_password""",
                    (university_id, name, email, password_hash, role, faculty, enrollment_year),
                ).fetchone()
                if role == "STUDENT":
                    conn.execute(
                        """INSERT INTO course_enrollments (student_id, course_code, faculty, academic_term)
                           SELECT %s, course_code, faculty, '2026/2027 Semester 2'
                             FROM courses WHERE faculty = %s AND semester = 2
                           ON CONFLICT (student_id, course_code, academic_term) DO NOTHING""",
                        (row["user_id"], faculty),
                    )
            return self._user(row)
        except sqlite3.IntegrityError as exc:
            raise RuleViolation("An account with that e-mail or university ID already exists.") from exc

    def update_account(self, user_id, name, email):
        try:
            with self._connect() as conn:
                row = conn.execute(
                    """UPDATE users
                          SET full_name = %s, email = %s
                        WHERE user_id = %s AND user_role IN ('STUDENT', 'LECTURER')
                        RETURNING user_id, university_id, full_name, email, password_hash,
                                  user_role, account_status, faculty, enrollment_year, must_change_password""",
                    (name, email, user_id),
                ).fetchone()
            return self._user(row) if row else None
        except sqlite3.IntegrityError as exc:
            raise RuleViolation("An account with that e-mail already exists.") from exc

    def deactivate_account(self, user_id):
        with self._connect() as conn:
            row = conn.execute(
                """UPDATE users SET account_status = 'INACTIVE'
                    WHERE user_id = %s AND user_role IN ('STUDENT', 'LECTURER')
                    RETURNING user_id""",
                (user_id,),
            ).fetchone()
        return bool(row)

    def lecturer_setup_status(self):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM lecturer_account_setup WHERE setup_key = 'course-lecturers'"
            ).fetchone()
        return bool(row)

    def list_course_lecturers(self):
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT c.lecturer, c.faculty, c.course_code, c.course_name, c.semester,
                          u.university_id, u.email, u.user_role
                     FROM courses c
                     LEFT JOIN users u ON u.user_id = c.lecturer_id
                    ORDER BY c.faculty, c.lecturer, c.semester, c.course_code"""
            ).fetchall()
        lecturers = {}
        for row in rows:
            key = (row["faculty"], row["lecturer"])
            lecturer = lecturers.setdefault(key, {
                "name": row["lecturer"], "faculty": row["faculty"],
                "universityId": row["university_id"], "email": row["email"],
                "role": row["user_role"], "courses": [],
            })
            lecturer["courses"].append({
                "courseCode": row["course_code"], "courseName": row["course_name"],
                "semester": row["semester"],
            })
        return {"provisioned": self.lecturer_setup_status(), "lecturers": list(lecturers.values())}

    def provision_course_lecturers(self, password_hash):
        try:
            with self._connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                if conn.execute(
                    "SELECT 1 FROM lecturer_account_setup WHERE setup_key = 'course-lecturers'"
                ).fetchone():
                    raise RuleViolation("Course lecturer accounts have already been provisioned.")
                instructors = conn.execute(
                    "SELECT DISTINCT lecturer, faculty FROM courses ORDER BY faculty, lecturer"
                ).fetchall()
                if not instructors:
                    raise RuleViolation("No course lecturers are configured.")

                accounts = []
                for instructor in instructors:
                    name, faculty = instructor["lecturer"], instructor["faculty"]
                    matches = conn.execute(
                        """SELECT user_id, university_id, email, user_role, account_status
                             FROM users
                            WHERE lower(full_name) = lower(%s) AND faculty = %s
                              AND user_role IN ('LECTURER', 'FACULTY_MEMBER')
                             """,
                        (name, faculty),
                    ).fetchall()
                    if len(matches) > 1:
                        raise RuleViolation(f"Multiple lecturer accounts match {name} in {faculty}.")

                    if matches:
                        account = matches[0]
                        if account["account_status"] != "ACTIVE":
                            raise RuleViolation(f"Reactivate {name}'s account before lecturer setup.")
                        conn.execute(
                            """UPDATE users
                                  SET user_role = 'LECTURER', password_hash = %s,
                                      must_change_password = TRUE
                                WHERE user_id = %s""",
                            (password_hash, account["user_id"]),
                        )
                    else:
                        email = _lecturer_email(name, faculty)
                        if conn.execute(
                            "SELECT 1 FROM users WHERE lower(email) = lower(%s)", (email,)
                        ).fetchone():
                            raise RuleViolation(f"The generated lecturer e-mail {email} is already in use.")
                        existing_ids = conn.execute(
                            "SELECT university_id FROM users WHERE university_id LIKE 'LEC-2026-%'"
                        ).fetchall()
                        number = max(
                            (int(row["university_id"].rsplit("-", 1)[-1])
                             for row in existing_ids
                             if row["university_id"].rsplit("-", 1)[-1].isdigit()),
                            default=0,
                        ) + 1
                        university_id = f"LEC-2026-{number:03d}"
                        account = conn.execute(
                            """INSERT INTO users
                                 (university_id, full_name, email, password_hash, user_role, faculty,
                                  must_change_password)
                               VALUES (%s, %s, %s, %s, 'LECTURER', %s, TRUE)
                               RETURNING user_id, university_id, email, user_role""",
                            (university_id, name, email, password_hash, faculty),
                        ).fetchone()

                    conn.execute(
                        "UPDATE courses SET lecturer_id = %s WHERE lecturer = %s AND faculty = %s",
                        (account["user_id"], name, faculty),
                    )
                    account_courses = conn.execute(
                        """SELECT course_code, course_name, semester FROM courses
                            WHERE lecturer_id = %s ORDER BY semester, course_code""",
                        (account["user_id"],),
                    ).fetchall()
                    accounts.append({
                        "name": name, "faculty": faculty, "universityId": account["university_id"],
                        "email": account["email"], "role": "LECTURER",
                        "courses": [{
                            "courseCode": course["course_code"], "courseName": course["course_name"],
                            "semester": course["semester"],
                        } for course in account_courses],
                    })

                conn.execute(
                    "INSERT INTO lecturer_account_setup (setup_key) VALUES ('course-lecturers')"
                )
            return accounts
        except sqlite3.IntegrityError as exc:
            raise RuleViolation("A lecturer account conflicts with an existing user or ID.") from exc

    def list_lecturer_courses(self, lecturer_id):
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT course_code, course_name, faculty, semester, credits
                     FROM courses WHERE lecturer_id = %s
                    ORDER BY semester, course_code""",
                (lecturer_id,),
            ).fetchall()
        return [{
            "courseCode": row["course_code"], "courseName": row["course_name"],
            "faculty": row["faculty"], "semester": row["semester"], "credits": row["credits"],
        } for row in rows]

    def get_lecturer_course(self, lecturer_id, course_code):
        with self._connect() as conn:
            row = conn.execute(
                """SELECT course_code, course_name, faculty, semester, credits
                     FROM courses WHERE lecturer_id = %s AND course_code = %s""",
                (lecturer_id, course_code),
            ).fetchone()
        if not row:
            return None
        return {
            "courseCode": row["course_code"], "courseName": row["course_name"],
            "faculty": row["faculty"], "semester": row["semester"], "credits": row["credits"],
        }

    def list_lecturer_course_students(self, lecturer_id, course_code):
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT u.user_id, u.university_id, u.full_name, u.email
                     FROM courses c
                     JOIN course_enrollments e ON e.course_code = c.course_code AND e.faculty = c.faculty
                     JOIN users u ON u.user_id = e.student_id AND u.faculty = e.faculty
                    WHERE c.lecturer_id = %s AND c.course_code = %s AND c.semester = 2
                      AND e.academic_term = '2026/2027 Semester 2' AND e.enrollment_status = 'ACTIVE'
                      AND u.user_role = 'STUDENT' AND u.account_status = 'ACTIVE'
                    ORDER BY u.full_name""",
                (lecturer_id, course_code),
            ).fetchall()
        return [{
            "userId": row["user_id"], "universityId": row["university_id"],
            "name": row["full_name"], "email": row["email"],
        } for row in rows]

    def list_lecturer_course_details(self, lecturer_id, course_code):
        with self._connect() as conn:
            students = conn.execute(
                """SELECT u.user_id, u.university_id, u.full_name, u.email
                     FROM courses c
                     JOIN course_enrollments e ON e.course_code = c.course_code AND e.faculty = c.faculty
                     JOIN users u ON u.user_id = e.student_id AND u.faculty = e.faculty
                    WHERE c.lecturer_id = %s AND c.course_code = %s AND c.semester = 2
                      AND e.academic_term = '2026/2027 Semester 2' AND e.enrollment_status = 'ACTIVE'
                      AND u.user_role = 'STUDENT' AND u.account_status = 'ACTIVE'
                    ORDER BY u.full_name""",
                (lecturer_id, course_code),
            ).fetchall()
            marks = conn.execute(
                """SELECT m.mark_id, m.student_id, u.university_id, u.full_name,
                          m.assessment_name, m.score, m.max_score, m.credit_score,
                          m.academic_term, m.recorded_at
                     FROM course_internal_marks m
                     JOIN courses c ON c.course_code = m.course_code AND c.faculty = m.faculty
                     JOIN users u ON u.user_id = m.student_id
                    WHERE c.lecturer_id = %s AND c.course_code = %s
                    ORDER BY m.recorded_at DESC, u.full_name""",
                (lecturer_id, course_code),
            ).fetchall()
            attendance = conn.execute(
                """SELECT a.student_id, u.university_id, u.full_name, a.attendance_date, a.attendance_status
                     FROM course_class_attendance a
                     JOIN courses c ON c.course_code = a.course_code AND c.faculty = a.faculty
                     JOIN users u ON u.user_id = a.student_id
                    WHERE c.lecturer_id = %s AND c.course_code = %s
                    ORDER BY a.attendance_date DESC, u.full_name""",
                (lecturer_id, course_code),
            ).fetchall()
            assignments = conn.execute(
                """SELECT assignment_id, title, instructions, due_date, max_points, created_at
                     FROM course_assignments
                    WHERE lecturer_id = %s AND course_code = %s
                    ORDER BY due_date, assignment_id DESC""",
                (lecturer_id, course_code),
            ).fetchall()
            announcements = conn.execute(
                """SELECT announcement_id, title, message, posted_at
                     FROM course_announcements
                    WHERE lecturer_id = %s AND course_code = %s
                    ORDER BY posted_at DESC, announcement_id DESC""",
                (lecturer_id, course_code),
            ).fetchall()
        return {
            "students": [{
                "userId": row["user_id"], "universityId": row["university_id"],
                "name": row["full_name"], "email": row["email"],
            } for row in students],
            "marks": [{
                "id": row["mark_id"], "studentId": row["student_id"], "universityId": row["university_id"],
                "studentName": row["full_name"], "assessment": row["assessment_name"],
                "score": float(row["score"]), "maxScore": float(row["max_score"]),
                "creditScore": float(row["credit_score"]),
                "term": row["academic_term"], "recordedAt": _iso(row["recorded_at"]),
            } for row in marks],
            "creditTests": _credit_test_summaries(
                [{
                    "studentId": row["user_id"], "studentName": row["full_name"],
                    "universityId": row["university_id"], "courseCode": course_code,
                    "academicTerm": "2026/2027 Semester 2",
                } for row in students],
                [{
                    "studentId": row["student_id"], "courseCode": course_code,
                    "assessment": row["assessment_name"], "creditScore": row["credit_score"],
                    "maxScore": float(row["max_score"]), "term": row["academic_term"],
                } for row in marks],
            ),
            "attendance": [{
                "studentId": row["student_id"], "universityId": row["university_id"],
                "studentName": row["full_name"], "date": _iso(row["attendance_date"]),
                "status": row["attendance_status"],
            } for row in attendance],
            "assignments": [{
                "id": row["assignment_id"], "title": row["title"], "instructions": row["instructions"],
                "dueDate": _iso(row["due_date"]), "maxPoints": float(row["max_points"]),
                "createdAt": _iso(row["created_at"]),
            } for row in assignments],
            "announcements": [{
                "id": row["announcement_id"], "title": row["title"], "message": row["message"],
                "postedAt": _iso(row["posted_at"]),
            } for row in announcements],
        }

    def save_course_credit_score(
        self, lecturer_id, course_code, student_id, assessment, credit_score, academic_term
    ):
        with self._connect() as conn:
            row = conn.execute(
                """INSERT INTO course_internal_marks
                     (student_id, lecturer_id, course_code, faculty, assessment_name, score, max_score,
                      credit_score, academic_term)
                   SELECT e.student_id, c.lecturer_id, c.course_code, c.faculty, %s, %s, 10, %s, %s
                     FROM courses c
                     JOIN course_enrollments e ON e.course_code = c.course_code AND e.faculty = c.faculty
                    WHERE c.lecturer_id = %s AND c.course_code = %s AND c.semester = 2
                      AND e.student_id = %s AND e.academic_term = %s AND e.enrollment_status = 'ACTIVE'
                   ON CONFLICT (student_id, course_code, assessment_name, academic_term) DO UPDATE SET
                     lecturer_id = EXCLUDED.lecturer_id, score = EXCLUDED.score,
                     max_score = EXCLUDED.max_score, credit_score = EXCLUDED.credit_score,
                     recorded_at = CURRENT_TIMESTAMP
                   RETURNING mark_id""",
                (assessment, credit_score, credit_score, academic_term,
                 lecturer_id, course_code, student_id, academic_term),
            ).fetchone()
        return bool(row)

    def save_course_class_attendance(self, lecturer_id, course_code, attendance_date, records):
        student_ids = [record["studentId"] for record in records]
        with self._connect() as conn:
            course = conn.execute(
                """SELECT faculty FROM courses
                    WHERE lecturer_id = %s AND course_code = %s AND semester = 2""",
                (lecturer_id, course_code),
            ).fetchone()
            if not course:
                return False
            enrolled = set()
            if student_ids:
                placeholders = ", ".join("?" for _ in student_ids)
                enrolled = {
                    row["student_id"] for row in conn.execute(
                        f"""SELECT student_id FROM course_enrollments
                             WHERE course_code = %s AND faculty = %s
                               AND academic_term = '2026/2027 Semester 2'
                               AND enrollment_status = 'ACTIVE'
                               AND student_id IN ({placeholders})""",
                        (course_code, course["faculty"], *student_ids),
                    ).fetchall()
                }
            if enrolled != set(student_ids):
                return False
            conn.executemany(
                """INSERT INTO course_class_attendance
                     (student_id, lecturer_id, course_code, faculty, attendance_date, attendance_status)
                   VALUES (%s, %s, %s, %s, %s, %s)
                   ON CONFLICT (student_id, course_code, attendance_date) DO UPDATE SET
                     lecturer_id = EXCLUDED.lecturer_id, attendance_status = EXCLUDED.attendance_status,
                     recorded_at = CURRENT_TIMESTAMP""",
                [
                    (r["studentId"], lecturer_id, course_code, course["faculty"], attendance_date, r["status"])
                    for r in records
                ],
            )
        return True

    def create_course_assignment(self, lecturer_id, course_code, title, instructions, due_date, max_points):
        with self._connect() as conn:
            row = conn.execute(
                """INSERT INTO course_assignments
                     (lecturer_id, course_code, faculty, title, instructions, due_date, max_points)
                   SELECT lecturer_id, course_code, faculty, %s, %s, %s, %s
                     FROM courses
                    WHERE lecturer_id = %s AND course_code = %s AND semester = 2
                   RETURNING assignment_id""",
                (title, instructions, due_date, max_points, lecturer_id, course_code),
            ).fetchone()
        return row["assignment_id"] if row else None

    def create_course_announcement(self, lecturer_id, course_code, title, message):
        with self._connect() as conn:
            row = conn.execute(
                """INSERT INTO course_announcements (lecturer_id, course_code, faculty, title, message)
                   SELECT lecturer_id, course_code, faculty, %s, %s
                     FROM courses
                    WHERE lecturer_id = %s AND course_code = %s AND semester = 2
                   RETURNING announcement_id""",
                (title, message, lecturer_id, course_code),
            ).fetchone()
        return row["announcement_id"] if row else None

    def list_student_learning(self, student_id):
        with self._connect() as conn:
            credit_test_roster = conn.execute(
                """SELECT e.student_id, c.course_code, c.course_name, e.academic_term,
                          u.full_name, u.university_id
                     FROM course_enrollments e
                     JOIN courses c ON c.course_code = e.course_code AND c.faculty = e.faculty
                     JOIN users u ON u.user_id = e.student_id AND u.faculty = e.faculty
                    WHERE e.student_id = %s AND c.semester = 2
                      AND e.academic_term = '2026/2027 Semester 2'
                      AND e.enrollment_status = 'ACTIVE'
                    ORDER BY c.course_code""",
                (student_id,),
            ).fetchall()
            marks = conn.execute(
                """SELECT m.student_id, c.course_code, c.course_name, m.assessment_name, m.score, m.max_score,
                          m.credit_score,
                          m.academic_term, m.recorded_at
                     FROM course_internal_marks m
                     JOIN courses c ON c.course_code = m.course_code AND c.faculty = m.faculty
                     JOIN course_enrollments e ON e.student_id = m.student_id
                          AND e.course_code = m.course_code AND e.faculty = m.faculty
                          AND e.academic_term = m.academic_term
                    WHERE m.student_id = %s AND c.semester = 2 AND e.enrollment_status = 'ACTIVE'
                    ORDER BY c.course_code, m.recorded_at DESC""",
                (student_id,),
            ).fetchall()
            assignments = conn.execute(
                """SELECT a.assignment_id, a.course_code, c.course_name, a.title, a.instructions,
                          a.due_date, a.max_points
                     FROM course_assignments a
                     JOIN courses c ON c.course_code = a.course_code AND c.faculty = a.faculty
                     JOIN course_enrollments e ON e.course_code = a.course_code AND e.student_id = %s
                          AND e.faculty = a.faculty
                          AND e.academic_term = '2026/2027 Semester 2' AND e.enrollment_status = 'ACTIVE'
                    WHERE c.semester = 2
                    ORDER BY a.due_date, a.assignment_id DESC""",
                (student_id,),
            ).fetchall()
            announcements = conn.execute(
                """SELECT a.announcement_id, a.course_code, c.course_name, a.title, a.message, a.posted_at
                     FROM course_announcements a
                     JOIN courses c ON c.course_code = a.course_code AND c.faculty = a.faculty
                     JOIN course_enrollments e ON e.course_code = a.course_code AND e.student_id = %s
                          AND e.faculty = a.faculty
                          AND e.academic_term = '2026/2027 Semester 2' AND e.enrollment_status = 'ACTIVE'
                    WHERE c.semester = 2
                    ORDER BY a.posted_at DESC, a.announcement_id DESC""",
                (student_id,),
            ).fetchall()
        return {
            "marks": [{
                "studentId": row["student_id"],
                "courseCode": row["course_code"], "courseName": row["course_name"],
                "assessment": row["assessment_name"], "score": float(row["score"]),
                "maxScore": float(row["max_score"]), "creditScore": float(row["credit_score"]),
                "term": row["academic_term"],
                "recordedAt": _iso(row["recorded_at"]),
            } for row in marks],
            "creditTests": _credit_test_summaries(
                [{
                    "studentId": row["student_id"], "studentName": row["full_name"],
                    "universityId": row["university_id"], "courseCode": row["course_code"],
                    "courseName": row["course_name"], "academicTerm": row["academic_term"],
                } for row in credit_test_roster],
                [{
                    "studentId": row["student_id"], "courseCode": row["course_code"],
                    "assessment": row["assessment_name"], "creditScore": row["credit_score"],
                    "maxScore": float(row["max_score"]), "term": row["academic_term"],
                } for row in marks],
            ),
            "assignments": [{
                "id": row["assignment_id"], "courseCode": row["course_code"], "courseName": row["course_name"],
                "title": row["title"], "instructions": row["instructions"], "dueDate": _iso(row["due_date"]),
                "maxPoints": float(row["max_points"]),
            } for row in assignments],
            "announcements": [{
                "id": row["announcement_id"], "courseCode": row["course_code"], "courseName": row["course_name"],
                "title": row["title"], "message": row["message"], "postedAt": _iso(row["posted_at"]),
            } for row in announcements],
        }

    def list_student_class_attendance(self, student_id):
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT a.course_code, c.course_name, c.semester, a.attendance_date, a.attendance_status
                     FROM course_class_attendance a
                     JOIN courses c ON c.course_code = a.course_code AND c.faculty = a.faculty
                    WHERE a.student_id = %s
                    ORDER BY a.attendance_date DESC, a.course_code""",
                (student_id,),
            ).fetchall()
        return [{
            "courseCode": row["course_code"], "courseName": row["course_name"],
            "semester": row["semester"], "date": _iso(row["attendance_date"]), "status": row["attendance_status"],
        } for row in rows]

    # ───── academic records ─────
    def get_course(self, course_code, faculty=None):
        query = """SELECT course_code, course_name, faculty, semester, lecturer
                     FROM courses WHERE upper(course_code) = upper(%s)"""
        params = [course_code]
        if faculty is not None:
            query += " AND faculty = %s"
            params.append(faculty)
        with self._connect() as conn:
            row = conn.execute(query, params).fetchone()
        if not row:
            return None
        return {"courseCode": row["course_code"], "courseName": row["course_name"], "faculty": row["faculty"],
                "semester": row["semester"], "lecturer": row["lecturer"]}

    def list_attendance(self, student_id):
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT a.course_code, c.course_name, c.semester, a.classes_attended,
                          a.classes_total, a.academic_term
                     FROM attendance_records a
                     JOIN courses c ON c.course_code = a.course_code AND c.faculty = a.faculty
                    WHERE a.student_id = %s
                    ORDER BY c.semester, c.course_code""", (student_id,)).fetchall()
        return [{"courseCode": row["course_code"], "courseName": row["course_name"], "semester": row["semester"],
                 "attended": row["classes_attended"], "total": row["classes_total"], "term": row["academic_term"]}
                for row in rows]

    def list_admin_attendance(self):
        with self._connect() as conn:
            student_rows = conn.execute(
                """SELECT a.attendance_id, u.user_id, u.university_id, u.full_name, u.email, u.faculty,
                          a.course_code, c.course_name, c.semester, a.classes_attended,
                          a.classes_total, a.academic_term
                     FROM attendance_records a
                     JOIN users u ON u.user_id = a.student_id
                     JOIN courses c ON c.course_code = a.course_code AND c.faculty = a.faculty
                    ORDER BY a.academic_term DESC, u.full_name, a.course_code"""
            ).fetchall()
            work_rows = conn.execute(
                """SELECT a.attendance_id, u.user_id, u.full_name, u.email, u.faculty,
                          a.work_date, a.attendance_status, a.notes
                     FROM lecturer_attendance a JOIN users u ON u.user_id = a.lecturer_id
                    ORDER BY a.work_date DESC, u.full_name LIMIT 500"""
            ).fetchall()
            class_rows = conn.execute(
                """SELECT a.attendance_id, u.user_id, u.full_name, u.email, u.faculty,
                          t.class_id, t.course_code, c.course_name, a.class_date, a.attendance_status
                     FROM lecturer_class_attendance a
                     JOIN users u ON u.user_id = a.lecturer_id
                     JOIN timetable_classes t ON t.class_id = a.timetable_class_id AND t.faculty = a.faculty
                     JOIN courses c ON c.course_code = t.course_code AND c.faculty = t.faculty
                    ORDER BY a.class_date DESC, u.full_name LIMIT 500"""
            ).fetchall()
        return {
            "studentAttendance": [{
                "id": r["attendance_id"], "studentId": r["user_id"], "universityId": r["university_id"],
                "studentName": r["full_name"],
                "email": r["email"], "faculty": r["faculty"], "courseCode": r["course_code"],
                "courseName": r["course_name"], "semester": r["semester"], "attended": r["classes_attended"],
                "total": r["classes_total"], "term": r["academic_term"],
            } for r in student_rows],
            "workAttendance": [{
                "id": r["attendance_id"], "lecturerId": r["user_id"], "lecturerName": r["full_name"],
                "email": r["email"], "faculty": r["faculty"], "date": r["work_date"].isoformat(),
                "status": r["attendance_status"], "notes": r["notes"],
            } for r in work_rows],
            "classAttendance": [{
                "id": r["attendance_id"], "lecturerId": r["user_id"], "lecturerName": r["full_name"],
                "email": r["email"], "faculty": r["faculty"], "classId": r["class_id"],
                "courseCode": r["course_code"], "courseName": r["course_name"],
                "date": r["class_date"].isoformat(), "status": r["attendance_status"],
            } for r in class_rows],
        }

    def save_student_attendance(self, student_id, course_code, term, attended, total):
        with self._connect() as conn:
            row = conn.execute(
                """INSERT INTO attendance_records
                     (student_id, faculty, course_code, classes_attended, classes_total, academic_term)
                   SELECT u.user_id, u.faculty, c.course_code, %s, %s, %s
                     FROM users u JOIN courses c ON c.faculty = u.faculty
                    WHERE u.user_id = %s AND u.user_role = 'STUDENT'
                      AND c.course_code = %s AND c.semester = %s
                   ON CONFLICT (student_id, course_code, academic_term) DO UPDATE SET
                     classes_attended = EXCLUDED.classes_attended,
                     classes_total = EXCLUDED.classes_total,
                     recorded_at = CURRENT_TIMESTAMP
                   RETURNING attendance_id""",
                (attended, total, term, student_id, course_code, int(term[-1])),
            ).fetchone()
        return row is not None

    def save_lecturer_work_attendance(self, lecturer_id, work_date, status, notes, recorded_by):
        with self._connect() as conn:
            row = conn.execute(
                """INSERT INTO lecturer_attendance
                     (lecturer_id, faculty, work_date, attendance_status, notes, recorded_by)
                   SELECT user_id, faculty, %s, %s, %s, %s FROM users
                    WHERE user_id = %s AND user_role = 'LECTURER'
                   ON CONFLICT (lecturer_id, work_date) DO UPDATE SET
                     attendance_status = EXCLUDED.attendance_status,
                     notes = EXCLUDED.notes,
                     recorded_by = EXCLUDED.recorded_by,
                     recorded_at = CURRENT_TIMESTAMP
                   RETURNING attendance_id""",
                (work_date, status, notes, recorded_by, lecturer_id),
            ).fetchone()
        return row is not None

    def save_lecturer_class_attendance(self, lecturer_id, class_id, class_date, status, recorded_by):
        with self._connect() as conn:
            row = conn.execute(
                """INSERT INTO lecturer_class_attendance
                     (timetable_class_id, lecturer_id, faculty, class_date, attendance_status, recorded_by)
                   SELECT t.class_id, u.user_id, t.faculty, %s, %s, %s
                     FROM timetable_classes t JOIN users u ON u.faculty = t.faculty
                    WHERE t.class_id = %s AND u.user_id = %s AND u.user_role = 'LECTURER'
                   ON CONFLICT (timetable_class_id, class_date) DO UPDATE SET
                     lecturer_id = EXCLUDED.lecturer_id,
                     attendance_status = EXCLUDED.attendance_status,
                     recorded_by = EXCLUDED.recorded_by,
                     recorded_at = CURRENT_TIMESTAMP
                   RETURNING attendance_id""",
                (class_date, status, recorded_by, class_id, lecturer_id),
            ).fetchone()
        return row is not None

    @staticmethod
    def _timetable_class(conn, class_id):
        row = conn.execute(
            """SELECT t.class_id, t.course_code, c.course_name, c.semester, t.faculty, c.lecturer,
                      t.day_index, t.slot_index, t.class_type, t.room
                 FROM timetable_classes t JOIN courses c
                   ON c.course_code = t.course_code AND c.faculty = t.faculty
                WHERE t.class_id = %s""", (class_id,)).fetchone()
        if not row:
            return None
        return {"id": row["class_id"], "code": row["course_code"], "courseName": row["course_name"],
                "faculty": row["faculty"], "semester": row["semester"], "lecturer": row["lecturer"], "day": row["day_index"],
                "slot": row["slot_index"], "type": row["class_type"], "room": row["room"]}

    def list_timetable(self, faculty=None):
        query = """SELECT t.class_id, t.course_code, c.course_name, c.semester, t.faculty, c.lecturer,
                          t.day_index, t.slot_index, t.class_type, t.room
                     FROM timetable_classes t JOIN courses c
                       ON c.course_code = t.course_code AND c.faculty = t.faculty"""
        params = ()
        if faculty is not None:
            query += " WHERE t.faculty = %s"
            params = (faculty,)
        query += " ORDER BY t.day_index, t.slot_index, t.faculty"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [{"id": row["class_id"], "code": row["course_code"], "courseName": row["course_name"],
                 "faculty": row["faculty"], "semester": row["semester"], "lecturer": row["lecturer"], "day": row["day_index"],
                 "slot": row["slot_index"], "type": row["class_type"], "room": row["room"]}
                for row in rows]

    def create_timetable_class(self, course_code, day, slot, class_type, room, created_by, faculty=None):
        try:
            with self._connect() as conn:
                query = """INSERT INTO timetable_classes
                         (course_code, faculty, day_index, slot_index, class_type, room, created_by)
                       SELECT course_code, faculty, %s, %s, %s, %s, %s
                         FROM courses WHERE course_code = %s"""
                params = [day, slot, class_type, room, created_by, course_code]
                if faculty is not None:
                    query += " AND faculty = %s"
                    params.append(faculty)
                row = conn.execute(query + " RETURNING class_id", params).fetchone()
                if not row:
                    raise RuleViolation("The selected course no longer exists.")
                return self._timetable_class(conn, row["class_id"])
        except sqlite3.IntegrityError:
            raise RuleViolation("That faculty already has a class scheduled in this time slot.")

    def delete_timetable_class(self, class_id, faculty=None):
        query = "DELETE FROM timetable_classes WHERE class_id = %s"
        params = [class_id]
        if faculty is not None:
            query += " AND faculty = %s"
            params.append(faculty)
        with self._connect() as conn:
            row = conn.execute(query + " RETURNING class_id", params).fetchone()
        return row is not None

    # ───── exams ─────
    def list_exams(self, student_id=None, faculty=None, lecturer_id=None):
        query = EXAM_SELECT
        params = {"sid": student_id}
        if faculty is not None:
            query += """ WHERE EXISTS (
                             SELECT 1 FROM courses c
                              WHERE c.course_code = a.course_code
                                AND c.faculty = :faculty
                         )"""
            params["faculty"] = faculty
        elif lecturer_id is not None:
            query += """ WHERE EXISTS (
                             SELECT 1 FROM courses c
                              WHERE c.course_code = a.course_code
                                AND c.lecturer_id = :lecturer_id
                         )"""
            params["lecturer_id"] = lecturer_id
        query += " ORDER BY a.exam_date_time"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [_exam(r) for r in rows]

    def lecturer_teaches_course(self, lecturer_id, course_code):
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM courses WHERE lecturer_id = %s AND course_code = %s",
                (lecturer_id, course_code),
            ).fetchone()
        return bool(row)

    def lecturer_owns_exam(self, lecturer_id, exam_id):
        with self._connect() as conn:
            row = conn.execute(
                """SELECT 1
                     FROM exams e
                     JOIN courses c ON c.course_code = e.course_code
                    WHERE e.exam_id = %s AND c.lecturer_id = %s""",
                (exam_id, lecturer_id),
            ).fetchone()
        return bool(row)

    def _exam_by_id(self, conn, exam_id):
        row = conn.execute(EXAM_SELECT + " WHERE a.exam_id = :eid", {"sid": None, "eid": exam_id}).fetchone()
        return _exam(row) if row else None

    def create_exam(self, d):
        try:
            with self._connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                exam_codes = conn.execute(
                    "SELECT exam_code FROM exams WHERE exam_code LIKE 'EX%'"
                ).fetchall()
                next_code = max(
                    (int(row["exam_code"][2:]) for row in exam_codes if row["exam_code"][2:].isdigit()),
                    default=100,
                ) + 1
                new_id = conn.execute(
                    """INSERT INTO exams (exam_code, exam_name, course_code, exam_date_time, registration_deadline,
                                          cancellation_deadline, room, capacity)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING exam_id""",
                    (f"EX{next_code}", d["name"], d["courseCode"], d["dateTime"], d["registrationDeadline"],
                     d["cancellationDeadline"], d["room"], d["capacity"])).fetchone()["exam_id"]
                return self._exam_by_id(conn, new_id)
        except sqlite3.IntegrityError as exc:
            if "CHECK constraint failed" in str(exc):
                raise RuleViolation("The dates are not consistent: deadlines must be on or before the exam.") from exc
            raise RuleViolation("Could not generate a unique exam code. Please try again.")

    def cancel_exam(self, exam_id):
        with self._connect() as conn:
            row = conn.execute("UPDATE exams SET exam_status = 'CANCELLED' WHERE exam_id = %s AND exam_status = 'SCHEDULED' "
                               "RETURNING exam_id", (exam_id,)).fetchone()
            if not row:
                if not conn.execute("SELECT 1 FROM exams WHERE exam_id = %s", (exam_id,)).fetchone():
                    return None
                raise RuleViolation("Only a scheduled exam can be cancelled.")
            return self._exam_by_id(conn, exam_id)

    def reopen_exam(self, exam_id):
        with self._connect() as conn:
            row = conn.execute("UPDATE exams SET exam_status = 'SCHEDULED' WHERE exam_id = %s AND exam_status = 'CANCELLED' "
                               "AND exam_date_time > CURRENT_TIMESTAMP RETURNING exam_id", (exam_id,)).fetchone()
            if not row:
                if not conn.execute("SELECT 1 FROM exams WHERE exam_id = %s", (exam_id,)).fetchone():
                    return None
                raise RuleViolation("Only a cancelled exam that has not started yet can be reopened.")
            return self._exam_by_id(conn, exam_id)

    # ───── registrations ─────
    def list_registrations(self, student_id):
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT r.registration_id, r.registration_status, r.registration_time,
                          e.exam_id, e.exam_code, e.exam_name, e.course_code, e.exam_date_time,
                          e.cancellation_deadline, e.room, e.exam_status,
                          (r.registration_status = 'ACTIVE' AND e.exam_status = 'SCHEDULED'
                           AND CURRENT_TIMESTAMP <= e.cancellation_deadline
                           AND CURRENT_TIMESTAMP < e.exam_date_time) AS can_cancel
                     FROM registrations r JOIN exams e ON e.exam_id = r.exam_id
                    WHERE r.student_id = %s ORDER BY r.registration_time DESC""", (student_id,)).fetchall()
        return [{"registrationId": r["registration_id"], "status": r["registration_status"],
                 "registeredAt": _iso(r["registration_time"]), "examId": r["exam_id"], "examCode": r["exam_code"],
                 "name": r["exam_name"], "courseCode": r["course_code"], "dateTime": _iso(r["exam_date_time"]),
                 "cancellationDeadline": _iso(r["cancellation_deadline"]), "room": r["room"],
                 "examStatus": r["exam_status"], "canCancel": r["can_cancel"]} for r in rows]

    def _call(self, function, student_id, exam_id):
        if function not in ("register_for_exam", "cancel_exam_registration"):
            raise ValueError(f"Unknown exam registration operation: {function}")
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            now = datetime.now(timezone.utc)
            exam = conn.execute("SELECT * FROM exams WHERE exam_id = %s", (exam_id,)).fetchone()
            if function == "register_for_exam":
                user = conn.execute(
                    "SELECT user_role, account_status, faculty FROM users WHERE user_id = %s",
                    (student_id,),
                ).fetchone()
                if not user or user["user_role"] != "STUDENT" or user["account_status"] != "ACTIVE":
                    raise RuleViolation("Only an active student account can register.")
                if not exam:
                    raise RuleViolation("Exam not found.")
                if not conn.execute(
                    "SELECT 1 FROM courses WHERE course_code = %s AND faculty = %s",
                    (exam["course_code"], user["faculty"]),
                ).fetchone():
                    raise RuleViolation("This exam is not for a course in your faculty.")
                if exam["exam_status"] != "SCHEDULED":
                    raise RuleViolation("This exam is not available.")
                if now > exam["registration_deadline"]:
                    raise RuleViolation("Registration deadline has passed.")
                if now >= exam["exam_date_time"]:
                    raise RuleViolation("The exam has already started.")

                registration = conn.execute(
                    "SELECT registration_id, registration_status FROM registrations WHERE student_id = %s AND exam_id = %s",
                    (student_id, exam_id),
                ).fetchone()
                if registration and registration["registration_status"] == "ACTIVE":
                    raise RuleViolation("You are already registered.")
                active_count = conn.execute(
                    "SELECT COUNT(*) AS count FROM registrations WHERE exam_id = %s AND registration_status = 'ACTIVE'",
                    (exam_id,),
                ).fetchone()["count"]
                if active_count >= exam["capacity"]:
                    raise RuleViolation("No seats are available.")
                if registration:
                    conn.execute(
                        """UPDATE registrations
                              SET registration_status = 'ACTIVE',
                                  registration_time = strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')
                            WHERE registration_id = %s""",
                        (registration["registration_id"],),
                    )
                else:
                    conn.execute(
                        "INSERT INTO registrations (student_id, exam_id) VALUES (%s, %s)",
                        (student_id, exam_id),
                    )
                return "Registration successful."

            if not exam:
                raise RuleViolation("Exam not found.")
            registration = conn.execute(
                """SELECT registration_id, registration_status FROM registrations
                    WHERE student_id = %s AND exam_id = %s""",
                (student_id, exam_id),
            ).fetchone()
            if not registration or registration["registration_status"] != "ACTIVE":
                raise RuleViolation("No active registration was found.")
            if exam["exam_status"] != "SCHEDULED":
                raise RuleViolation("This exam cannot be cancelled.")
            if now > exam["cancellation_deadline"]:
                raise RuleViolation("Cancellation deadline has passed.")
            if now >= exam["exam_date_time"]:
                raise RuleViolation("The exam has already started.")
            conn.execute(
                "UPDATE registrations SET registration_status = 'CANCELLED' WHERE registration_id = %s",
                (registration["registration_id"],),
            )
            return "Registration cancelled successfully."

    def register(self, student_id, exam_id):
        return self._call("register_for_exam", student_id, exam_id)

    def cancel_registration(self, student_id, exam_id):
        return self._call("cancel_exam_registration", student_id, exam_id)
