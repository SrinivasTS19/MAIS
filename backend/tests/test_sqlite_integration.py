from datetime import datetime, timedelta, timezone
import sqlite3

import pytest

from errors import RuleViolation
from init_db import apply_credit_score_migration
from repository import SQLiteRepo


def create_repo(tmp_path):
    repo = SQLiteRepo(tmp_path / "test.sqlite3")
    with repo._connect() as conn:
        lecturer_id = conn.execute(
            """INSERT INTO users
                 (university_id, full_name, email, password_hash, user_role, faculty)
               VALUES ('LEC-2026-001', 'Dr. Novak', 'novak@example.edu', 'hash', 'LECTURER', 'Informatics')
               RETURNING user_id"""
        ).fetchone()["user_id"]
        student_ids = [
            conn.execute(
                """INSERT INTO users
                     (university_id, full_name, email, password_hash, user_role, faculty)
                   VALUES (%s, %s, %s, 'hash', 'STUDENT', 'Informatics')
                   RETURNING user_id""",
                (f"IN26-00{index}", f"Student {index}", f"student{index}@example.edu"),
            ).fetchone()["user_id"]
            for index in (1, 2)
        ]
        conn.execute(
            """INSERT INTO courses (course_code, course_name, faculty, semester, lecturer, lecturer_id)
               VALUES ('INF201', 'Object-Oriented Programming', 'Informatics', 2, 'Dr. Novak', %s)""",
            (lecturer_id,),
        )
        conn.execute(
            """INSERT INTO course_enrollments (student_id, course_code, faculty, academic_term)
               VALUES (%s, 'INF201', 'Informatics', '2026/2027 Semester 2'),
                      (%s, 'INF201', 'Informatics', '2026/2027 Semester 2')""",
            student_ids,
        )
    return repo, lecturer_id, student_ids


def test_lecturer_posts_are_visible_to_enrolled_students(tmp_path):
    repo, lecturer_id, student_ids = create_repo(tmp_path)

    assignment_id = repo.create_course_assignment(
        lecturer_id, "INF201", "Lab report", "Submit the report.", "2027-01-20", 20
    )
    announcement_id = repo.create_course_announcement(
        lecturer_id, "INF201", "Room change", "The next class is in room B2."
    )
    learning = repo.list_student_learning(student_ids[0])

    assert assignment_id is not None
    assert announcement_id is not None
    assert learning["assignments"][0]["title"] == "Lab report"
    assert learning["announcements"][0]["title"] == "Room change"


def test_three_credit_tests_are_summarized_for_lecturers_and_students(tmp_path):
    repo, lecturer_id, student_ids = create_repo(tmp_path)
    student_id = student_ids[0]

    for test_number, score in enumerate((5, 5, 6), start=1):
        assert repo.save_course_credit_score(
            lecturer_id, "INF201", student_id, f"Credit Test {test_number}",
            score, "2026/2027 Semester 2",
        )

    lecturer_data = repo.list_lecturer_course_details(lecturer_id, "INF201")
    student_result = next(
        result for result in lecturer_data["creditTests"] if result["studentId"] == student_id
    )
    pending_result = next(
        result for result in lecturer_data["creditTests"] if result["studentId"] == student_ids[1]
    )
    assert student_result["testScores"] == [5, 5, 6]
    assert student_result["totalScore"] == 16
    assert student_result["result"] == "PASS"
    assert pending_result["completedTests"] == 0
    assert pending_result["result"] == "PENDING"
    assert all(mark["maxScore"] == 10 for mark in lecturer_data["marks"])

    learning = repo.list_student_learning(student_id)
    learner_result = next(
        result for result in learning["creditTests"] if result["courseCode"] == "INF201"
    )
    assert learner_result["totalScore"] == 16
    assert learner_result["result"] == "PASS"

    assert repo.save_course_credit_score(
        lecturer_id, "INF201", student_id, "Credit Test 3", 5, "2026/2027 Semester 2"
    )
    updated_result = next(
        result for result in repo.list_lecturer_course_details(lecturer_id, "INF201")["creditTests"]
        if result["studentId"] == student_id
    )
    assert updated_result["totalScore"] == 15
    assert updated_result["result"] == "FAIL"


def test_credit_score_migration_keeps_original_marks_and_scales_to_zero_thirty(tmp_path):
    database = sqlite3.connect(tmp_path / "legacy.sqlite3")
    database.execute("CREATE TABLE course_internal_marks (score NUMERIC, max_score NUMERIC)")
    database.executemany(
        "INSERT INTO course_internal_marks (score, max_score) VALUES (?, ?)",
        [(5, 20), (12, 20), (25, 20)],
    )

    migrated = apply_credit_score_migration(database)
    rows = database.execute(
        "SELECT score, max_score, credit_score FROM course_internal_marks ORDER BY score"
    ).fetchall()
    database.close()

    assert migrated == 3
    assert rows == [(5, 20, 8), (12, 20, 18), (25, 20, 30)]


def test_credit_score_migration_relaxes_old_minimum_constraint(tmp_path):
    database = sqlite3.connect(tmp_path / "constrained.sqlite3")
    database.execute("""CREATE TABLE course_internal_marks (
        mark_id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL, lecturer_id INTEGER NOT NULL, course_code TEXT NOT NULL,
        faculty TEXT NOT NULL, assessment_name TEXT NOT NULL,
        score NUMERIC NOT NULL, max_score NUMERIC NOT NULL,
        academic_term TEXT NOT NULL, recorded_at TEXT NOT NULL,
        credit_score NUMERIC CHECK (credit_score BETWEEN 16 AND 30),
        UNIQUE (student_id, course_code, assessment_name, academic_term)
    )""")
    database.execute(
        """INSERT INTO course_internal_marks
             (student_id, lecturer_id, course_code, faculty, assessment_name, score, max_score,
              academic_term, recorded_at, credit_score)
           VALUES (1, 2, 'INF201', 'Informatics', 'Legacy', 5, 20,
                   '2026/2027 Semester 2', '2026-12-01', 16)"""
    )

    migrated = apply_credit_score_migration(database)
    row = database.execute(
        "SELECT score, max_score, credit_score FROM course_internal_marks"
    ).fetchone()
    database.execute(
        """INSERT INTO course_internal_marks
             (student_id, lecturer_id, course_code, faculty, assessment_name, score, max_score,
              academic_term, recorded_at, credit_score)
           VALUES (1, 2, 'INF201', 'Informatics', 'Zero', 0, 30,
                   '2026/2027 Semester 2', '2026-12-02', 0)"""
    )
    database.close()

    assert migrated == 1
    assert row == (5, 20, 8)


def test_exam_registration_enforces_capacity_and_releases_cancelled_seat(tmp_path):
    repo, _, student_ids = create_repo(tmp_path)
    now = datetime.now(timezone.utc)
    exam_time = now + timedelta(days=3)
    exam = repo.create_exam({
        "name": "Database Systems",
        "courseCode": "INF201",
        "dateTime": exam_time.isoformat(),
        "registrationDeadline": (now + timedelta(days=1)).isoformat(),
        "cancellationDeadline": (now + timedelta(days=2)).isoformat(),
        "room": "B1",
        "capacity": 1,
    })

    assert repo.register(student_ids[0], exam["id"]) == "Registration successful."
    with pytest.raises(RuleViolation, match="No seats are available"):
        repo.register(student_ids[1], exam["id"])
    assert repo.cancel_registration(student_ids[0], exam["id"]) == "Registration cancelled successfully."
    assert repo.register(student_ids[1], exam["id"]) == "Registration successful."

    exam_row = next(row for row in repo.list_exams(student_ids[1]) if row["id"] == exam["id"])
    assert exam_row["registered"] == 1
    assert exam_row["placesRemaining"] == 0
    assert exam_row["registeredByMe"] is True
