"""API tests (no database needed). Run from the backend folder:  py -m pytest"""
from datetime import date, datetime, timedelta, timezone

from password_policy import DEFAULT_PASSWORDS
from tests.fake_repo import PASSWORD

H = {"X-Requested-With": "shikshana"}


def login(client, email="alex.student@example.edu", password=None, role=None, faculty=None):
    if password is None:
        if role is not None:
            password = DEFAULT_PASSWORDS[role]
        elif email.lower() == "adimn@shikshana.edu":
            password = DEFAULT_PASSWORDS["ADMINISTRATIVE_STAFF"]
        elif email.lower() == "m.novak@example.edu":
            password = DEFAULT_PASSWORDS["LECTURER"]
        else:
            password = PASSWORD
    body = {"email": email, "password": password}
    if role is not None:
        body["role"] = role
    if faculty is not None:
        body["faculty"] = faculty
    return client.post("/api/auth/login", json=body, headers=H)


def exam_by_code(client, code):
    return next(e for e in client.get("/api/exams").get_json()["exams"] if e["examCode"] == code)


def new_exam_payload(**over):
    now = datetime.now(timezone.utc)
    exam = datetime(now.year, 12, 20, 10, tzinfo=timezone.utc)
    if exam <= now + timedelta(days=5):
        exam = exam.replace(year=exam.year + 1)
    body = {"name": "Databases", "courseCode": "INF201", "room": "B1", "capacity": 20,
            "dateTime": exam.isoformat(), "registrationDeadline": (exam - timedelta(days=3)).isoformat()}
    body.update(over)
    return body


# ───── health & static files ─────
def test_health(client):
    assert client.get("/api/health").get_json()["status"] == "ok"


def test_backend_source_is_not_served(client):
    assert client.get("/backend/app.py").status_code == 404
    assert client.get("/backend/sqlite_schema.sql").status_code == 404
    assert client.get("/../backend/app.py").status_code == 404


def test_pages_are_served(client):
    assert client.get("/login.html").status_code == 200
    assert client.get("/js/core.js").status_code == 200


# ───── users module ─────
def test_api_requires_login(client):
    assert client.get("/api/exams").status_code == 401
    assert client.get("/api/registrations/mine").status_code == 401


def test_login_wrong_password_and_unknown_email_look_the_same(client):
    a = login(client, password="wrong")
    b = login(client, email="nobody@example.edu")
    assert a.status_code == b.status_code == 401
    assert a.get_json() == b.get_json()


def test_suspended_account_cannot_log_in(client):
    assert login(client, email="sam@example.edu").status_code == 401


def test_login_me_logout(client):
    r = login(client)
    assert r.status_code == 200 and r.get_json()["user"]["role"] == "STUDENT"
    assert r.get_json()["user"]["faculty"] == "Informatics"
    assert "passwordHash" not in r.get_json()["user"]
    assert client.get("/api/auth/me").get_json()["user"]["name"] == "Alex Student"
    client.post("/api/auth/logout", headers=H)
    assert client.get("/api/auth/me").status_code == 401


def test_admin_can_log_in_with_updated_email(client):
    response = login(client, email="adimn@shikshana.edu",
                     role="ADMINISTRATIVE_STAFF", faculty="Administration")
    assert response.status_code == 200
    assert response.get_json()["user"]["email"] == "adimn@shikshana.edu"


def test_student_lecturer_and_admin_must_change_role_default_on_first_login(client):
    repo = client.application.extensions["repo"]
    cases = [
        ("alex.student@example.edu", "STUDENT", "Informatics", 1, "Stu12345"),
        ("m.novak@example.edu", "LECTURER", "Informatics", 3, "Lec12345"),
        ("k.horvath@example.edu", "FACULTY_MEMBER", "Informatics", 20, "Fac12345"),
        ("adimn@shikshana.edu", "ADMINISTRATIVE_STAFF", "Administration", 4, "Adm12345"),
    ]
    for email, role, faculty, user_id, new_password in cases:
        user = next(user for user in repo.users if user["userId"] == user_id)
        user["mustChangePassword"] = True
        signed_in = login(client, email=email, role=role, faculty=faculty)
        assert signed_in.status_code == 200
        assert signed_in.get_json()["user"]["mustChangePassword"] is True
        assert client.get("/api/exams").status_code == 403

        changed = client.post("/api/auth/change-password", json={
            "currentPassword": DEFAULT_PASSWORDS[role],
            "newPassword": new_password,
            "confirmPassword": new_password,
        }, headers=H)
        assert changed.status_code == 200
        client.post("/api/auth/logout", headers=H)
        assert login(client, email=email, password=DEFAULT_PASSWORDS[role],
                    role=role, faculty=faculty).status_code == 401
        new_login = login(client, email=email, password=new_password, role=role, faculty=faculty)
        assert new_login.status_code == 200
        assert new_login.get_json()["user"]["mustChangePassword"] is False
        client.post("/api/auth/logout", headers=H)


def test_admin_password_reset_requires_temporary_password_change(client):
    login(client, email="adimn@shikshana.edu")
    response = client.post("/api/admin/accounts/1/reset-password", headers=H)
    assert response.status_code == 200
    credentials = response.get_json()
    temporary_password = credentials["temporaryPassword"]
    assert credentials["user"]["mustChangePassword"] is True
    assert "passwordHash" not in credentials["user"]

    client.post("/api/auth/logout", headers=H)
    signed_in = login(client, email="alex.student@example.edu", password=temporary_password)
    assert signed_in.status_code == 200
    assert signed_in.get_json()["user"]["mustChangePassword"] is True
    blocked = client.get("/api/exams")
    assert blocked.status_code == 403
    assert blocked.get_json()["error"] == "You must change your password before continuing."

    changed = client.post("/api/auth/change-password", json={
        "currentPassword": temporary_password,
        "newPassword": "Stud1234",
        "confirmPassword": "Stud1234",
    }, headers=H)
    assert changed.status_code == 200
    assert client.get("/api/exams").status_code == 200

    client.post("/api/auth/logout", headers=H)
    assert login(client, email="alex.student@example.edu", password=temporary_password).status_code == 401
    signed_in = login(client, email="alex.student@example.edu", password="Stud1234")
    assert signed_in.status_code == 200
    assert signed_in.get_json()["user"]["mustChangePassword"] is False


def test_admin_password_reset_is_limited_to_active_student_and_academic_staff_accounts(client):
    login(client)
    assert client.post("/api/admin/accounts/1/reset-password", headers=H).status_code == 403

    login(client, email="adimn@shikshana.edu")
    assert client.post("/api/admin/accounts/4/reset-password", headers=H).status_code == 404
    assert client.post("/api/admin/accounts/5/reset-password", headers=H).status_code == 409
    reset_faculty_member = client.post("/api/admin/accounts/20/reset-password", headers=H)
    assert reset_faculty_member.status_code == 200
    assert reset_faculty_member.get_json()["temporaryPassword"] == DEFAULT_PASSWORDS["FACULTY_MEMBER"]


def test_student_can_change_password(client):
    assert login(client).status_code == 200
    changed = client.post("/api/auth/change-password", json={
        "currentPassword": PASSWORD,
        "newPassword": "New123ab",
        "confirmPassword": "New123ab",
    }, headers=H)
    assert changed.status_code == 200
    assert changed.get_json()["message"] == "Password changed successfully."

    client.post("/api/auth/logout", headers=H)
    assert login(client, password=PASSWORD).status_code == 401
    assert login(client, password="New123ab").status_code == 200


def test_lecturer_can_change_shared_temporary_password(client):
    assert login(client, email="m.novak@example.edu", role="LECTURER",
                 faculty="Informatics").status_code == 200
    changed = client.post("/api/auth/change-password", json={
        "currentPassword": DEFAULT_PASSWORDS["LECTURER"],
        "newPassword": "Lect1234",
        "confirmPassword": "Lect1234",
    }, headers=H)
    assert changed.status_code == 200

    client.post("/api/auth/logout", headers=H)
    assert login(client, email="m.novak@example.edu", password=DEFAULT_PASSWORDS["LECTURER"],
                 role="LECTURER", faculty="Informatics").status_code == 401
    assert login(client, email="m.novak@example.edu", password="Lect1234",
                 role="LECTURER", faculty="Informatics").status_code == 200


def test_change_password_validates_current_password_and_confirmation(client):
    assert login(client).status_code == 200
    wrong_current = client.post("/api/auth/change-password", json={
        "currentPassword": "wrong",
        "newPassword": "New123ab",
        "confirmPassword": "New123ab",
    }, headers=H)
    assert wrong_current.status_code == 401

    mismatch = client.post("/api/auth/change-password", json={
        "currentPassword": PASSWORD,
        "newPassword": "New123ab",
        "confirmPassword": "different",
    }, headers=H)
    assert mismatch.status_code == 400

    short_password = client.post("/api/auth/change-password", json={
        "currentPassword": PASSWORD,
        "newPassword": "short",
        "confirmPassword": "short",
    }, headers=H)
    assert short_password.status_code == 400
    non_alphanumeric = client.post("/api/auth/change-password", json={
        "currentPassword": PASSWORD,
        "newPassword": "New@1234",
        "confirmPassword": "New@1234",
    }, headers=H)
    assert non_alphanumeric.status_code == 400
    missing_digit = client.post("/api/auth/change-password", json={
        "currentPassword": PASSWORD,
        "newPassword": "NewPassA",
        "confirmPassword": "NewPassA",
    }, headers=H)
    assert missing_digit.status_code == 400


def test_student_can_reset_password_with_email_and_university_id(client):
    reset = client.post("/api/auth/forgot-password", json={
        "email": "alex.student@example.edu",
        "universityId": "IN26-001",
        "newPassword": "Reset123",
        "confirmPassword": "Reset123",
    }, headers=H)
    assert reset.status_code == 200
    assert login(client, password=PASSWORD).status_code == 401
    assert login(client, password="Reset123").status_code == 200


def test_forgot_password_rejects_wrong_identity_or_staff(client):
    wrong = client.post("/api/auth/forgot-password", json={
        "email": "alex.student@example.edu",
        "universityId": "WRONG-ID",
        "newPassword": "Reset123",
        "confirmPassword": "Reset123",
    }, headers=H)
    assert wrong.status_code == 401

    staff = client.post("/api/auth/forgot-password", json={
        "email": "m.novak@example.edu",
        "universityId": "LEC-0042",
        "newPassword": "Reset123",
        "confirmPassword": "Reset123",
    }, headers=H)
    assert staff.status_code == 401


def test_login_checks_selected_role_and_accepts_faculty_context(client):
    assert login(client, role="STUDENT", faculty="Informatics").status_code == 200
    mismatch = login(client, role="LECTURER", faculty="Informatics")
    wrong_password = login(client, password="wrong", role="STUDENT", faculty="Informatics")
    assert mismatch.status_code == 401
    assert mismatch.get_json() == wrong_password.get_json()
    assert login(client, role="STUDENT", faculty="Unknown").status_code == 400
    assert login(client, role="STUDENT").status_code == 400
    assert login(client, role="STUDENT", faculty="Administration").status_code == 400


def test_student_login_is_bound_to_one_faculty(client):
    correct = login(client, email="sai.prasad@students.edu", role="STUDENT", faculty="Economics")
    assert correct.status_code == 200
    assert correct.get_json()["user"]["faculty"] == "Economics"
    assert login(client, email="sai.prasad@students.edu", role="STUDENT", faculty="Electrical").status_code == 401


def test_academic_reads_are_authenticated_and_faculty_scoped(client):
    login(client, email="sai.prasad@students.edu", role="STUDENT", faculty="Economics")
    attendance = client.get("/api/attendance")
    timetable = client.get("/api/timetable")
    assert [row["courseCode"] for row in attendance.get_json()["records"]] == [
        "ECO101", "ECO201", "ECO202", "ECO203", "ECO204"
    ]
    assert [row["code"] for row in timetable.get_json()["classes"]] == ["ECO101", "ECO201"]

    login(client, email="m.novak@example.edu", role="LECTURER", faculty="Informatics")
    assert client.get("/api/attendance").status_code == 403
    assert {row["faculty"] for row in client.get("/api/timetable").get_json()["classes"]} == {"Informatics"}


def test_timetable_management_is_staff_only_and_faculty_scoped(client):
    login(client, email="m.novak@example.edu", role="LECTURER", faculty="Informatics")
    created = client.post("/api/timetable", json={
        "courseCode": "INF102", "day": 1, "slot": 4, "type": "Lecture", "room": "A204"
    }, headers=H)
    assert created.status_code == 201
    class_id = created.get_json()["classItem"]["id"]
    assert client.post("/api/timetable", json={
        "courseCode": "MEC101", "day": 2, "slot": 4, "type": "Lecture", "room": "M101"
    }, headers=H).status_code == 403
    assert client.post("/api/timetable", json={
        "courseCode": "INF102", "day": 0, "slot": 1, "type": "Lecture", "room": "A204"
    }, headers=H).status_code == 409
    assert client.delete("/api/timetable/2", headers=H).status_code == 404
    assert client.delete(f"/api/timetable/{class_id}", headers=H).status_code == 200

    login(client)
    assert client.post("/api/timetable", json={
        "courseCode": "INF102", "day": 1, "slot": 4, "type": "Lecture", "room": "A204"
    }, headers=H).status_code == 403


def test_admin_schedules_duplicate_course_code_for_selected_faculty(client):
    repo = client.application.extensions["repo"]
    duplicate = next(course.copy() for course in repo.courses if course["courseCode"] == "INF101")
    duplicate.update(faculty="Economics", courseName="Economics INF101", lecturer="Dr. A. Sen")
    repo.courses.append(duplicate)
    login(client, email="adimn@shikshana.edu")

    response = client.post("/api/timetable", json={
        "courseCode": "INF101", "faculty": "Economics", "day": 1, "slot": 4,
        "type": "Lecture", "room": "E202",
    }, headers=H)

    assert response.status_code == 201
    assert response.get_json()["classItem"]["faculty"] == "Economics"
    assert response.get_json()["classItem"]["courseName"] == "Economics INF101"


def test_post_without_ajax_header_is_rejected(client):
    assert client.post("/api/auth/login", json={"email": "a", "password": "b"}).status_code == 400


def test_user_list_is_staff_only(client):
    login(client)
    assert client.get("/api/users").status_code == 403
    login(client, email="adimn@shikshana.edu")
    users = client.get("/api/users").get_json()["users"]
    students = [u for u in users if u["role"] == "STUDENT" and u["status"] == "ACTIVE"]
    assert all("passwordHash" not in u for u in users)
    assert {u["faculty"] for u in students} == {"Informatics", "Mechanics", "Economics", "Electrical"}
    assert all(u["faculty"] in {"Informatics", "Mechanics", "Economics", "Electrical"} for u in students)
    assert all(sum(u["faculty"] == faculty for u in students) >= 2
               for faculty in {"Informatics", "Mechanics", "Economics", "Electrical"})


def test_lecturer_directory_only_includes_students_in_their_faculty(client):
    login(client, email="m.novak@example.edu")
    response = client.get("/api/users")
    assert response.status_code == 200
    users = response.get_json()["users"]
    assert users
    assert all(user["role"] == "STUDENT" and user["faculty"] == "Informatics" for user in users)
    assert all("passwordHash" not in user for user in users)


def test_only_administrative_staff_can_create_student_and_lecturer_accounts(client):
    payload = {"name": "New Student", "email": "new.student@example.edu",
               "role": "STUDENT", "faculty": "Informatics", "enrollmentYear": 2026}
    assert login(client).status_code == 200
    assert client.post("/api/admin/accounts", json=payload, headers=H).status_code == 403

    login(client, email="adimn@shikshana.edu")
    created = client.post("/api/admin/accounts", json=payload, headers=H)
    assert created.status_code == 201
    user = created.get_json()["user"]
    temporary_password = created.get_json()["temporaryPassword"]
    assert user["universityId"] == "IN26-005"
    assert user["role"] == "STUDENT" and user["faculty"] == "Informatics"
    assert user["enrollmentYear"] == 2026
    assert user["mustChangePassword"] is True
    assert "passwordHash" not in user
    assert temporary_password == DEFAULT_PASSWORDS["STUDENT"]

    lecturer = client.post("/api/admin/accounts", json={
        "name": "New Lecturer", "email": "new.lecturer@example.edu",
        "role": "LECTURER", "faculty": "Economics"
    }, headers=H)
    assert lecturer.status_code == 201
    assert lecturer.get_json()["user"]["role"] == "LECTURER"
    assert lecturer.get_json()["temporaryPassword"] == DEFAULT_PASSWORDS["LECTURER"]
    assert lecturer.get_json()["user"]["mustChangePassword"] is True
    assert login(client, email=user["email"], password=temporary_password,
                 role="STUDENT", faculty="Informatics").status_code == 200


def test_student_account_requires_a_valid_enrollment_year(client):
    login(client, email="adimn@shikshana.edu")
    payload = {"name": "New Student", "email": "new.student@example.edu",
               "role": "STUDENT", "faculty": "Informatics", "enrollmentYear": 2100}
    assert client.post("/api/admin/accounts", json=payload, headers=H).status_code == 400


def test_admin_can_edit_and_deactivate_student_and_lecturer_accounts(client):
    login(client)
    body = {"name": "Updated Student", "email": "updated.student@example.edu"}
    assert client.put("/api/admin/accounts/1", json=body, headers=H).status_code == 403
    assert client.delete("/api/admin/accounts/1", headers=H).status_code == 403

    login(client, email="adimn@shikshana.edu")
    updated = client.put("/api/admin/accounts/1", json=body, headers=H)
    assert updated.status_code == 200
    assert updated.get_json()["user"]["name"] == body["name"]
    assert updated.get_json()["user"]["email"] == body["email"]
    assert updated.get_json()["user"]["universityId"] == "IN26-001"
    assert "passwordHash" not in updated.get_json()["user"]

    duplicate_email = client.put("/api/admin/accounts/1", json={
        "name": "Updated Student", "email": "mia.student@example.edu"
    }, headers=H)
    assert duplicate_email.status_code == 409
    assert client.put("/api/admin/accounts/4", json=body, headers=H).status_code == 404
    assert client.delete("/api/admin/accounts/4", headers=H).status_code == 404

    student_client = client.application.test_client()
    assert login(student_client, email="mia.student@example.edu").status_code == 200
    deactivated = client.delete("/api/admin/accounts/2", headers=H)
    assert deactivated.status_code == 200
    inactive = next(u for u in client.get("/api/users").get_json()["users"] if u["userId"] == 2)
    assert inactive["status"] == "INACTIVE"
    assert student_client.get("/api/auth/me").status_code == 401

    lecturer = client.post("/api/admin/accounts", json={
        "name": "New Lecturer", "email": "new.lecturer@example.edu",
        "role": "LECTURER", "faculty": "Economics"
    }, headers=H).get_json()["user"]
    updated_lecturer = client.put(f"/api/admin/accounts/{lecturer['userId']}", json={
        "name": "Updated Lecturer", "email": "updated.lecturer@example.edu"
    }, headers=H)
    assert updated_lecturer.status_code == 200
    assert updated_lecturer.get_json()["user"]["name"] == "Updated Lecturer"
    assert client.delete(f"/api/admin/accounts/{lecturer['userId']}", headers=H).status_code == 200


def test_admin_provisions_course_lecturers_once_with_unique_login_ids(client):
    login(client, email="adimn@shikshana.edu")
    response = client.get("/api/admin/lecturers")
    assert response.status_code == 200
    assert len(response.get_json()["lecturers"]) == 16
    assert response.get_json()["provisioned"] is False

    created = client.post("/api/admin/lecturers/provision", json={}, headers=H)
    assert created.status_code == 201
    data = created.get_json()
    assert len(data["accounts"]) == 16
    assert len({account["universityId"] for account in data["accounts"]}) == 16
    assert len({account["email"] for account in data["accounts"]}) == 16
    assert data["temporaryPassword"] == DEFAULT_PASSWORDS["LECTURER"]
    assert all(account["role"] == "LECTURER" for account in data["accounts"])

    repeated = client.post("/api/admin/lecturers/provision", json={}, headers=H)
    assert repeated.status_code == 409
    assert client.get("/api/admin/lecturers").get_json()["provisioned"] is True


def test_lecturers_can_manage_only_assigned_current_courses(client):
    login(client, email="adimn@shikshana.edu")
    provisioned = client.post("/api/admin/lecturers/provision", json={}, headers=H).get_json()
    kovac = next(account for account in provisioned["accounts"] if account["name"] == "Dr. A. Kovac")
    lecturer_login = client.post("/api/auth/login", json={
        "loginId": kovac["universityId"], "password": provisioned["temporaryPassword"],
        "role": "LECTURER", "faculty": "Informatics",
    }, headers=H)
    assert lecturer_login.status_code == 200
    assert lecturer_login.get_json()["user"]["mustChangePassword"] is True
    password_change = client.post("/api/auth/change-password", json={
        "currentPassword": provisioned["temporaryPassword"],
        "newPassword": "Kovac123",
        "confirmPassword": "Kovac123",
    }, headers=H)
    assert password_change.status_code == 200
    courses = client.get("/api/teaching/courses").get_json()["courses"]
    assert any(course["courseCode"] == "INF202" and course["semester"] == 2 for course in courses)
    assert all(course["faculty"] == "Informatics" for course in courses)
    assert client.get("/api/teaching/courses/MEC201").status_code == 404
    assert client.post("/api/teaching/courses/INF102/marks", json={
        "studentId": 1, "assessment": "Test 1", "creditScore": 16,
    }, headers=H).status_code == 409

    repo = client.application.extensions["repo"]
    repo.internal_marks.append({
        "id": 900, "studentId": 1, "universityId": "IN26-001", "studentName": "Alex Student",
        "courseCode": "INF202", "faculty": "Informatics", "assessment": "Internal Test 1",
        "score": 14.0, "maxScore": 20.0, "creditScore": 21,
        "term": "2026/2027 Semester 2", "recordedAt": "2026-12-01T00:00:00+00:00",
    })
    invalid_tests = (
        {"studentId": 1, "testNumber": 1, "testScore": -0.01},
        {"studentId": 1, "testNumber": 1, "testScore": 10.01},
        {"studentId": 1, "testNumber": 0, "testScore": 5},
        {"studentId": 1, "testNumber": 4, "testScore": 5},
    )
    for invalid_test in invalid_tests:
        assert client.post("/api/teaching/courses/INF202/marks", json={
            **invalid_test,
        }, headers=H).status_code == 400
    for test_number, test_score in ((1, 0), (2, 9), (3, 6)):
        assert client.post("/api/teaching/courses/INF202/marks", json={
            "studentId": 1, "testNumber": test_number, "testScore": test_score,
        }, headers=H).status_code == 200
    for test_number, test_score in ((1, 5), (2, 5), (3, 5)):
        assert client.post("/api/teaching/courses/INF202/marks", json={
            "studentId": 6, "testNumber": test_number, "testScore": test_score,
        }, headers=H).status_code == 200

    course_data = client.get("/api/teaching/courses/INF202").get_json()
    student_one_tests = next(item for item in course_data["creditTests"] if item["studentId"] == 1)
    student_six_tests = next(item for item in course_data["creditTests"] if item["studentId"] == 6)
    assert student_one_tests["testScores"] == [0, 9, 6]
    assert student_one_tests["totalScore"] == 15
    assert student_one_tests["result"] == "FAIL"
    assert student_six_tests["totalScore"] == 15
    assert student_six_tests["result"] == "FAIL"

    mark = client.post("/api/teaching/courses/INF202/marks", json={
        "studentId": 1, "testNumber": 2, "testScore": 10,
    }, headers=H)
    assert mark.status_code == 200
    course_data = client.get("/api/teaching/courses/INF202").get_json()
    student_one_tests = next(item for item in course_data["creditTests"] if item["studentId"] == 1)
    assert student_one_tests["testScores"] == [0, 10, 6]
    assert student_one_tests["totalScore"] == 16
    assert student_one_tests["result"] == "PASS"
    saved_test = next(item for item in course_data["marks"] if item["assessment"] == "Credit Test 2")
    assert saved_test["score"] == 10 and saved_test["maxScore"] == 10
    saved_mark = next(item for item in course_data["marks"] if item["assessment"] == "Internal Test 1")
    assert saved_mark["score"] == 14 and saved_mark["maxScore"] == 20
    assert saved_mark["creditScore"] == 21
    attendance = client.post("/api/teaching/courses/INF202/attendance", json={
        "date": date.today().isoformat(),
        "records": [{"studentId": 1, "status": "PRESENT"}],
    }, headers=H)
    assert attendance.status_code == 200
    assignment = client.post("/api/teaching/courses/INF202/assignments", json={
        "title": "Design exercise", "instructions": "Submit a short design.",
        "dueDate": date.today().isoformat(), "maxPoints": 20,
    }, headers=H)
    assert assignment.status_code == 201
    announcement = client.post("/api/teaching/courses/INF202/announcements", json={
        "title": "Lab update", "message": "The lab starts at 10:00.",
    }, headers=H)
    assert announcement.status_code == 201
    assert course_data["students"]
    assert client.post("/api/teaching/courses/INF201/announcements", json={
        "title": "Wrong lecturer", "message": "This must not be posted.",
    }, headers=H).status_code == 404

    login(client)
    learning = client.get("/api/learning").get_json()
    learning_mark = next(item for item in learning["marks"] if item["assessment"] == "Internal Test 1")
    assert learning_mark["score"] == 14 and learning_mark["maxScore"] == 20
    assert learning_mark["creditScore"] == 21
    student_learning_tests = next(item for item in learning["creditTests"] if item["courseCode"] == "INF202")
    assert student_learning_tests["totalScore"] == 16
    assert student_learning_tests["result"] == "PASS"
    assert any(item["title"] == "Design exercise" for item in learning["assignments"])
    assert any(item["title"] == "Lab update" for item in learning["announcements"])
    login(client, email="aarav.sharma@example.edu")
    other_student_learning = client.get("/api/learning").get_json()
    assert all(item["assessment"] != "Internal Test 1" for item in other_student_learning["marks"])
    other_student_tests = next(
        item for item in other_student_learning["creditTests"] if item["courseCode"] == "INF202"
    )
    assert other_student_tests["totalScore"] == 15
    assert other_student_tests["result"] == "FAIL"
    assert any(item["title"] == "Design exercise" for item in other_student_learning["assignments"])
    assert any(item["title"] == "Lab update" for item in other_student_learning["announcements"])
    repo = client.application.extensions["repo"]
    repo.course_enrollments.remove((6, "INF202", "Informatics", "2026/2027 Semester 2", "ACTIVE"))
    unenrolled_learning = client.get("/api/learning").get_json()
    assert not any(item["courseCode"] == "INF202" for item in unenrolled_learning["assignments"])
    assert not any(item["courseCode"] == "INF202" for item in unenrolled_learning["announcements"])
    assert not any(item["courseCode"] == "INF202" for item in unenrolled_learning["creditTests"])
    login(client)
    attendance_data = client.get("/api/attendance").get_json()
    assert any(item["courseCode"] == "INF202" for item in attendance_data["courseAttendance"])
    assert client.get("/api/teaching/courses").status_code == 403


def test_administrative_attendance_management_is_faculty_validated(client):
    login(client)
    assert client.get("/api/admin/attendance").status_code == 403
    login(client, email="adimn@shikshana.edu")
    assert client.get("/api/admin/attendance").status_code == 200

    student_record = client.post("/api/admin/attendance/student", json={
        "studentId": 1, "courseCode": "INF201", "term": "2026/2027 Semester 2",
        "attended": 7, "total": 9
    }, headers=H)
    assert student_record.status_code == 200
    invalid_student_record = client.post("/api/admin/attendance/student", json={
        "studentId": 1, "courseCode": "MEC201", "term": "2026/2027 Semester 2",
        "attended": 7, "total": 9
    }, headers=H)
    assert invalid_student_record.status_code == 400

    workday = client.post("/api/admin/attendance/lecturer-workday", json={
        "lecturerId": 3, "date": "2026-12-01", "status": "PRESENT", "notes": "On campus"
    }, headers=H)
    assert workday.status_code == 200
    class_record = client.post("/api/admin/attendance/lecturer-class", json={
        "lecturerId": 3, "classId": 4, "date": "2026-12-01", "status": "PRESENT"
    }, headers=H)
    assert class_record.status_code == 200
    mismatched_class = client.post("/api/admin/attendance/lecturer-class", json={
        "lecturerId": 3, "classId": 2, "date": "2026-12-01", "status": "PRESENT"
    }, headers=H)
    assert mismatched_class.status_code == 400


# ───── registration module ─────
def test_student_registers_and_sees_it_in_history(client):
    login(client)
    e = exam_by_code(client, "EX101")
    assert e["canRegister"] and not e["registeredByMe"]
    r = client.post("/api/registrations", json={"examId": e["id"]}, headers=H)
    assert r.status_code == 201
    assert exam_by_code(client, "EX101")["registeredByMe"] is True
    regs = client.get("/api/registrations/mine").get_json()["registrations"]
    assert [x["examCode"] for x in regs] == ["EX101"] and regs[0]["canCancel"] is True


def test_students_only_see_exams_for_their_faculty_across_semesters(client):
    login(client, email="sai.prasad@students.edu", role="STUDENT", faculty="Economics")
    exams = client.get("/api/exams").get_json()["exams"]
    assert {exam["courseCode"] for exam in exams} == {"ECO101", "ECO201", "ECO202", "ECO203", "ECO204"}

    login(client)
    exams = client.get("/api/exams").get_json()["exams"]
    assert {exam["courseCode"] for exam in exams} == {"INF201", "INF202", "INF203", "INF204"}

    login(client, email="priya.nair@example.edu", role="STUDENT", faculty="Mechanics")
    exams = client.get("/api/exams").get_json()["exams"]
    assert {exam["courseCode"] for exam in exams} == {"MEC201", "MEC202", "MEC203", "MEC204"}

    login(client, email="ananya.iyer@example.edu", role="STUDENT", faculty="Electrical")
    exams = client.get("/api/exams").get_json()["exams"]
    assert {exam["courseCode"] for exam in exams} == {"ELE201", "ELE202", "ELE203", "ELE204"}


def test_admin_exam_is_visible_to_students_in_the_course_faculty(client):
    login(client, email="adimn@shikshana.edu")
    response = client.post("/api/exams", json=new_exam_payload(courseCode="MEC101"), headers=H)
    assert response.status_code == 201
    exam_id = response.get_json()["exam"]["id"]

    login(client, email="priya.nair@example.edu", role="STUDENT", faculty="Mechanics")
    mechanics_exams = client.get("/api/exams").get_json()["exams"]
    assert any(exam["id"] == exam_id for exam in mechanics_exams)

    login(client)
    informatics_exams = client.get("/api/exams").get_json()["exams"]
    assert not any(exam["id"] == exam_id for exam in informatics_exams)


def test_lecturers_only_see_and_manage_exams_for_their_assigned_subjects(client):
    login(client, email="m.novak@example.edu")
    exams = client.get("/api/exams").get_json()["exams"]
    assert {exam["courseCode"] for exam in exams} == {"INF201"}

    assigned = client.post("/api/exams", json=new_exam_payload(courseCode="INF201"), headers=H)
    assert assigned.status_code == 201
    unassigned = client.post("/api/exams", json=new_exam_payload(courseCode="INF202"), headers=H)
    assert unassigned.status_code == 403

    assert all(exam["courseCode"] != "INF202" for exam in exams)
    assert client.post("/api/exams/2/cancel", headers=H).status_code == 403
    assert client.post("/api/exams/1/cancel", headers=H).status_code == 200
    assert client.post("/api/exams/1/reopen", headers=H).status_code == 200


def test_student_can_register_for_any_semester_in_their_faculty(client):
    login(client, email="adimn@shikshana.edu")
    other_faculty = exam_by_code(client, "EX101")
    first_semester = exam_by_code(client, "EX117")
    login(client, email="sai.prasad@students.edu", role="STUDENT", faculty="Economics")
    response = client.post("/api/registrations", json={"examId": other_faculty["id"]}, headers=H)
    assert response.status_code == 409
    assert "course in your faculty" in response.get_json()["error"]
    response = client.post("/api/registrations", json={"examId": first_semester["id"]}, headers=H)
    assert response.status_code == 201


def test_duplicate_registration_is_refused(client):
    login(client)
    eid = exam_by_code(client, "EX101")["id"]
    client.post("/api/registrations", json={"examId": eid}, headers=H)
    r = client.post("/api/registrations", json={"examId": eid}, headers=H)
    assert r.status_code == 409 and "already" in r.get_json()["error"]


def test_full_exam_refuses_registration(client):
    login(client)
    login(client, email="sai.prasad@students.edu", role="STUDENT", faculty="Economics")
    e = exam_by_code(client, "EX109")
    assert e["placesRemaining"] == 0 and not e["canRegister"]
    r = client.post("/api/registrations", json={"examId": e["id"]}, headers=H)
    assert r.status_code == 409 and "seats" in r.get_json()["error"]


def test_past_exam_refuses_registration(client):
    login(client)
    assert client.post("/api/registrations", json={"examId": 99}, headers=H).status_code == 409


def test_cancel_then_register_again(client):
    login(client)
    eid = exam_by_code(client, "EX101")["id"]
    client.post("/api/registrations", json={"examId": eid}, headers=H)
    assert client.post(f"/api/registrations/{eid}/cancel", headers=H).status_code == 200
    assert client.get("/api/registrations/mine").get_json()["registrations"][0]["status"] == "CANCELLED"
    assert client.post(f"/api/registrations/{eid}/cancel", headers=H).status_code == 409   # nothing active left
    assert client.post("/api/registrations", json={"examId": eid}, headers=H).status_code == 201


def test_students_only_see_their_own_registrations(client):
    login(client)
    assert client.get("/api/registrations/mine").get_json()["registrations"] == []
    login(client, email="mia.student@example.edu")
    assert [r["examCode"] for r in client.get("/api/registrations/mine").get_json()["registrations"]] == ["EX102"]


def test_student_id_in_request_body_is_ignored(client):
    login(client)                                        # Alex is user 1
    eid = exam_by_code(client, "EX101")["id"]
    client.post("/api/registrations", json={"examId": eid, "studentId": 2}, headers=H)
    login(client, email="mia.student@example.edu")
    assert all(r["examCode"] != "EX101" for r in client.get("/api/registrations/mine").get_json()["registrations"])


def test_staff_cannot_register_and_bad_input_is_400(client):
    login(client, email="adimn@shikshana.edu")
    assert client.post("/api/registrations", json={"examId": 1}, headers=H).status_code == 403
    assert client.get("/api/registrations/mine").get_json()["registrations"] == []
    login(client)
    assert client.post("/api/registrations", json={"examId": "1"}, headers=H).status_code == 400
    assert client.post("/api/registrations", json={}, headers=H).status_code == 400


# ───── exams module ─────
def test_student_cannot_manage_exams(client):
    login(client)
    assert client.post("/api/exams", json=new_exam_payload(), headers=H).status_code == 403
    assert client.post("/api/exams/1/cancel", headers=H).status_code == 403


def test_staff_create_cancel_reopen_exam(client):
    login(client, email="adimn@shikshana.edu")
    r = client.post("/api/exams", json=new_exam_payload(), headers=H)
    assert r.status_code == 201
    exam = r.get_json()["exam"]
    assert exam["courseCode"] == "INF201" and exam["placesRemaining"] == 20
    assert client.post(f"/api/exams/{exam['id']}/cancel", headers=H).get_json()["exam"]["status"] == "CANCELLED"
    assert client.post(f"/api/exams/{exam['id']}/cancel", headers=H).status_code == 409
    assert client.post(f"/api/exams/{exam['id']}/reopen", headers=H).get_json()["exam"]["status"] == "SCHEDULED"
    assert client.post("/api/exams/12345/cancel", headers=H).status_code == 404


def test_new_exam_validation(client):
    login(client, email="adimn@shikshana.edu")
    now = datetime.now(timezone.utc)
    valid = new_exam_payload()
    exam_date = datetime.fromisoformat(valid["dateTime"])
    after_exam_deadline = dict(valid, registrationDeadline=(exam_date + timedelta(days=1)).isoformat())
    after_exam_cancellation = dict(valid, cancellationDeadline=(exam_date + timedelta(days=1)).isoformat())
    bad = [new_exam_payload(name=""), new_exam_payload(capacity=0), new_exam_payload(capacity="20"),
           new_exam_payload(capacity=True), new_exam_payload(dateTime="not a date"),
           new_exam_payload(dateTime=(now - timedelta(days=1)).isoformat()),
           after_exam_deadline, after_exam_cancellation,
           new_exam_payload(dateTime="2030-01-01T10:00:00")]                      # missing time zone
    for body in bad:
        assert client.post("/api/exams", json=body, headers=H).status_code == 400, body


def test_exam_creation_rejects_unknown_courses(client):
    login(client, email="adimn@shikshana.edu")
    assert client.post("/api/exams", json=new_exam_payload(courseCode="TDS"), headers=H).status_code == 400
    assert client.post("/api/exams", json=new_exam_payload(courseCode="MEC101"), headers=H).status_code == 201
    repo = client.application.extensions["repo"]
    repo.courses.append({
        "courseCode": "MaS", "courseName": "Modelling and Simulation", "faculty": "Informatics",
        "semester": 4, "lecturer": "Dr. A. Kovac",
    })
    mixed_case = client.post("/api/exams", json=new_exam_payload(courseCode="mas"), headers=H)
    assert mixed_case.status_code == 201
    assert mixed_case.get_json()["exam"]["courseCode"] == "MaS"


def test_exam_dates_accept_any_future_month_and_year(client):
    login(client, email="adimn@shikshana.edu")
    exam_date = datetime.now(timezone.utc) + timedelta(days=400)
    payload = new_exam_payload(
        dateTime=exam_date.isoformat(),
        registrationDeadline=(exam_date - timedelta(days=3)).isoformat(),
    )
    assert client.post("/api/exams", json=payload, headers=H).status_code == 201


def test_cancelled_exam_cannot_be_registered(client):
    login(client, email="adimn@shikshana.edu")
    client.post("/api/exams/1/cancel", headers=H)
    login(client)
    assert exam_by_code(client, "EX101")["canRegister"] is False
    assert client.post("/api/registrations", json={"examId": 1}, headers=H).status_code == 409


def test_unknown_api_route_is_json(client):
    r = client.get("/api/nothing")
    assert r.status_code == 404 and "error" in r.get_json()
