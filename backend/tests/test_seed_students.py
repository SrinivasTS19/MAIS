import pytest

from seed_students import FACULTIES, SAMPLE, assign_ids, clean, load_csv


def test_builtin_student_roster_covers_every_faculty_with_multiple_students():
    counts = {faculty: sum(student[2] == faculty for student in SAMPLE) for faculty in FACULTIES}
    assert all(count >= 2 for count in counts.values())


def test_student_import_requires_one_valid_faculty():
    student = clean("Sai Prasad", "sai.prasad@students.edu", None, "Economics", "test")
    assert student["faculty"] == "Economics"
    with pytest.raises(ValueError, match="faculty must be one of"):
        clean("Sai Prasad", "sai.prasad@students.edu", None, "", "test")


def test_legacy_sample_roster_maps_sai_to_one_faculty(tmp_path):
    roster = tmp_path / "students.csv"
    roster.write_text("name,email,university_id\nSai Prasad,sai.prasad@students.edu,STU-2026-019\n", encoding="utf-8")

    students = load_csv(roster)

    assert students[0]["faculty"] == "Economics"
    assert students[0]["enrollment_year"] == 2026


def test_assigned_student_ids_include_faculty_and_enrollment_year():
    students = [
        clean("Sai Prasad", "sai.prasad@students.edu", None, "Economics", "test", 2026),
        clean("New Student", "new@example.edu", None, "Informatics", "test", 2027),
    ]

    assign_ids(students, ["EN26-004", "IN27-008"])

    assert [student["uid"] for student in students] == ["EN26-005", "IN27-009"]


def test_custom_csv_requires_faculty_for_unknown_student(tmp_path):
    roster = tmp_path / "students.csv"
    roster.write_text("name,email\nTaylor Student,taylor@example.edu\n", encoding="utf-8")

    with pytest.raises(ValueError, match="faculty must be one of"):
        load_csv(roster)
