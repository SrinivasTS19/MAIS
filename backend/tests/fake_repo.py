"""In-memory stand-in for SQLiteRepo so the API can be tested without a database.

It mirrors the rules written in sqlite_schema.sql. It does NOT test the SQL itself:
that is covered by the SQLite integration tests.
"""
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

from errors import RuleViolation
from password_policy import DEFAULT_PASSWORDS
from repository import _credit_test_summaries

PASSWORD = DEFAULT_PASSWORDS["STUDENT"]
NOW = lambda: datetime.now(timezone.utc)   # noqa: E731


class FakeRepo:
    def __init__(self):
        password_hashes = {
            role: generate_password_hash(password, method="pbkdf2:sha256")
            for role, password in DEFAULT_PASSWORDS.items()
        }

        def user(uid, uni, name, email, role, faculty="Informatics", status="ACTIVE"):
            return {"userId": uid, "universityId": uni, "name": name, "email": email, "role": role,
                    "status": status, "faculty": faculty,
                    "enrollmentYear": 2026 if role == "STUDENT" and "26-" in uni else None,
                    "passwordHash": password_hashes[role],
                    "mustChangePassword": False}

        self.users = [
            user(1, "IN26-001", "Alex Student", "alex.student@example.edu", "STUDENT", "Informatics"),
            user(2, "ME26-001", "Mia Student", "mia.student@example.edu", "STUDENT", "Mechanics"),
            user(3, "LEC-0042", "Dr. M. Novak", "m.novak@example.edu", "LECTURER", "Informatics"),
            user(4, "ADM-001", "Office Administrator", "adimn@shikshana.edu", "ADMINISTRATIVE_STAFF", "Administration"),
            user(5, "IN25-001", "Sam Suspended", "sam@example.edu", "STUDENT", "Informatics", "SUSPENDED"),
            user(6, "IN26-002", "Aarav Sharma", "aarav.sharma@example.edu", "STUDENT", "Informatics"),
            user(7, "IN26-003", "Karthik Reddy", "karthik.reddy@example.edu", "STUDENT", "Informatics"),
            user(8, "IN26-004", "Arjun Singh", "arjun.singh@example.edu", "STUDENT", "Informatics"),
            user(9, "ME26-002", "Priya Nair", "priya.nair@example.edu", "STUDENT", "Mechanics"),
            user(10, "ME26-003", "Sneha Patel", "sneha.patel@example.edu", "STUDENT", "Mechanics"),
            user(11, "ME26-004", "Kavya Rao", "kavya.rao@example.edu", "STUDENT", "Mechanics"),
            user(12, "ME26-005", "Nithin", "nithin.tuke@students.edu", "STUDENT", "Mechanics"),
            user(13, "EN26-001", "Rahul Verma", "rahul.verma@example.edu", "STUDENT", "Economics"),
            user(14, "EN26-002", "Rohan Mehta", "rohan.mehta@example.edu", "STUDENT", "Economics"),
            user(15, "EN26-003", "Andru Alwin", "andru.alwin@students.edu", "STUDENT", "Economics"),
            user(16, "EN26-004", "Sai Prasad", "sai.prasad@students.edu", "STUDENT", "Economics"),
            user(17, "EL26-001", "Ananya Iyer", "ananya.iyer@example.edu", "STUDENT", "Electrical"),
            user(18, "EL26-002", "Divya Menon", "divya.menon@example.edu", "STUDENT", "Electrical"),
            user(19, "EL26-003", "Christo Tuke", "christo.tuke@students.edu", "STUDENT", "Electrical"),
            user(20, "FAC-002", "Dr. K. Horvath", "k.horvath@example.edu", "FACULTY_MEMBER", "Informatics"),
        ]
        self.work_attendance = []
        self.class_attendance = []
        self.lecturer_setup = False
        self.lecturer_assignments = {"INF101": 3, "INF201": 3, "INF204": 20}
        self.internal_marks = []
        self.course_attendance = []
        self.assignments = []
        self.announcements = []
        self.courses = [
            {"courseCode": "INF101", "courseName": "Programming Fundamentals", "faculty": "Informatics",
             "semester": 1, "lecturer": "Dr. M. Novak"},
            {"courseCode": "INF102", "courseName": "Engineering Mathematics I", "faculty": "Informatics",
             "semester": 1, "lecturer": "Dr. A. Kovac"},
            {"courseCode": "INF201", "courseName": "Object-Oriented Programming", "faculty": "Informatics",
             "semester": 2, "lecturer": "Dr. M. Novak"},
            {"courseCode": "INF202", "courseName": "Data Structures", "faculty": "Informatics",
             "semester": 2, "lecturer": "Dr. A. Kovac"},
            {"courseCode": "INF203", "courseName": "Database Systems", "faculty": "Informatics",
             "semester": 2, "lecturer": "Ing. P. Urban"},
            {"courseCode": "INF204", "courseName": "Discrete Mathematics", "faculty": "Informatics",
             "semester": 2, "lecturer": "Dr. K. Horvath"},
            {"courseCode": "MEC101", "courseName": "Engineering Mathematics I", "faculty": "Mechanics",
             "semester": 1, "lecturer": "Dr. R. Mehta"},
            {"courseCode": "MEC201", "courseName": "Thermodynamics I", "faculty": "Mechanics",
             "semester": 2, "lecturer": "Dr. R. Mehta"},
            {"courseCode": "MEC202", "courseName": "Fluid Mechanics I", "faculty": "Mechanics",
             "semester": 2, "lecturer": "Dr. L. Novak"},
            {"courseCode": "MEC203", "courseName": "Manufacturing Processes", "faculty": "Mechanics",
             "semester": 2, "lecturer": "Eng. P. Dvorak"},
            {"courseCode": "MEC204", "courseName": "Strength of Materials", "faculty": "Mechanics",
             "semester": 2, "lecturer": "Dr. S. Rao"},
            {"courseCode": "ECO101", "courseName": "Principles of Microeconomics", "faculty": "Economics",
             "semester": 1, "lecturer": "Dr. A. Sen"},
            {"courseCode": "ECO201", "courseName": "Macroeconomics", "faculty": "Economics",
             "semester": 2, "lecturer": "Dr. A. Sen"},
            {"courseCode": "ECO202", "courseName": "Econometrics I", "faculty": "Economics",
             "semester": 2, "lecturer": "Dr. M. Klein"},
            {"courseCode": "ECO203", "courseName": "Public Finance", "faculty": "Economics",
             "semester": 2, "lecturer": "Dr. N. Iyer"},
            {"courseCode": "ECO204", "courseName": "Financial Accounting", "faculty": "Economics",
             "semester": 2, "lecturer": "Dr. T. Novak"},
            {"courseCode": "ELE101", "courseName": "Circuit Analysis I", "faculty": "Electrical",
             "semester": 1, "lecturer": "Dr. P. Shah"},
            {"courseCode": "ELE201", "courseName": "Circuit Analysis II", "faculty": "Electrical",
             "semester": 2, "lecturer": "Dr. P. Shah"},
            {"courseCode": "ELE202", "courseName": "Electronic Devices", "faculty": "Electrical",
             "semester": 2, "lecturer": "Dr. J. Novak"},
            {"courseCode": "ELE203", "courseName": "Electromagnetic Fields", "faculty": "Electrical",
             "semester": 2, "lecturer": "Eng. S. Kulkarni"},
            {"courseCode": "ELE204", "courseName": "Signals and Systems", "faculty": "Electrical",
             "semester": 2, "lecturer": "Dr. E. Urban"},
        ]
        self.course_enrollments = {
            (student["userId"], course["courseCode"], course["faculty"],
             "2026/2027 Semester 2", "ACTIVE")
            for student in self.users if student["role"] == "STUDENT" and student["status"] == "ACTIVE"
            for course in self.courses
            if course["semester"] == 2 and course["faculty"] == student["faculty"]
        }
        self.attendance = {
            1: [{"courseCode": "INF101", "courseName": "Programming Fundamentals", "semester": 1,
                 "attended": 8, "total": 10, "term": "2026/2027 Semester 1"},
                {"courseCode": "INF201", "courseName": "Object-Oriented Programming", "semester": 2,
                 "attended": 6, "total": 8, "term": "2026/2027 Semester 2"},
                {"courseCode": "INF202", "courseName": "Data Structures", "semester": 2,
                 "attended": 7, "total": 9, "term": "2026/2027 Semester 2"},
                {"courseCode": "INF203", "courseName": "Database Systems", "semester": 2,
                 "attended": 5, "total": 8, "term": "2026/2027 Semester 2"},
                {"courseCode": "INF204", "courseName": "Discrete Mathematics", "semester": 2,
                 "attended": 8, "total": 10, "term": "2026/2027 Semester 2"}],
            2: [{"courseCode": "MEC101", "courseName": "Engineering Mathematics I", "semester": 1,
                 "attended": 7, "total": 9, "term": "2026/2027 Semester 1"}],
            16: [{"courseCode": "ECO101", "courseName": "Principles of Microeconomics", "semester": 1,
                  "attended": 8, "total": 10, "term": "2026/2027 Semester 1"},
                 {"courseCode": "ECO201", "courseName": "Macroeconomics", "semester": 2,
                  "attended": 8, "total": 10, "term": "2026/2027 Semester 2"},
                 {"courseCode": "ECO202", "courseName": "Econometrics I", "semester": 2,
                  "attended": 7, "total": 9, "term": "2026/2027 Semester 2"},
                 {"courseCode": "ECO203", "courseName": "Public Finance", "semester": 2,
                  "attended": 6, "total": 8, "term": "2026/2027 Semester 2"},
                 {"courseCode": "ECO204", "courseName": "Financial Accounting", "semester": 2,
                  "attended": 9, "total": 10, "term": "2026/2027 Semester 2"}],
        }
        self.timetable = [
            {"id": 1, "code": "INF101", "courseName": "Programming Fundamentals", "faculty": "Informatics",
             "lecturer": "Dr. M. Novak", "day": 0, "slot": 1, "type": "Lecture", "room": "B302"},
            {"id": 4, "code": "INF201", "courseName": "Object-Oriented Programming", "faculty": "Informatics",
             "lecturer": "Dr. M. Novak", "day": 0, "slot": 2, "type": "Lecture", "room": "B303"},
            {"id": 2, "code": "MEC101", "courseName": "Engineering Mathematics I", "faculty": "Mechanics",
             "lecturer": "Dr. R. Mehta", "day": 0, "slot": 1, "type": "Lecture", "room": "M101"},
            {"id": 5, "code": "MEC201", "courseName": "Thermodynamics I", "faculty": "Mechanics",
             "lecturer": "Dr. R. Mehta", "day": 0, "slot": 3, "type": "Lecture", "room": "M102"},
            {"id": 3, "code": "ECO101", "courseName": "Principles of Microeconomics", "faculty": "Economics",
             "lecturer": "Dr. A. Sen", "day": 0, "slot": 1, "type": "Lecture", "room": "E101"},
            {"id": 6, "code": "ECO201", "courseName": "Macroeconomics", "faculty": "Economics",
             "lecturer": "Dr. A. Sen", "day": 0, "slot": 2, "type": "Lecture", "room": "E102"},
        ]
        self._next_timetable_id = 7
        d = lambda days: NOW() + timedelta(days=days)   # noqa: E731
        self.exams = []
        self._next_exam = 1
        for code, name, course, days, cap in [
            ("EX101", "Object-Oriented Programming", "INF201", 9, 24),
            ("EX102", "Data Structures", "INF202", 12, 24),
            ("EX103", "Database Systems", "INF203", 16, 24),
            ("EX104", "Discrete Mathematics", "INF204", 23, 24),
            ("EX105", "Thermodynamics I", "MEC201", 10, 20),
            ("EX106", "Fluid Mechanics I", "MEC202", 13, 20),
            ("EX107", "Manufacturing Processes", "MEC203", 17, 20),
            ("EX108", "Strength of Materials", "MEC204", 24, 20),
            ("EX109", "Macroeconomics", "ECO201", 9, 1),
            ("EX110", "Econometrics I", "ECO202", 13, 18),
            ("EX111", "Public Finance", "ECO203", 17, 12),
            ("EX112", "Financial Accounting", "ECO204", 25, 26),
            ("EX113", "Circuit Analysis II", "ELE201", 11, 22),
            ("EX114", "Electronic Devices", "ELE202", 14, 22),
            ("EX115", "Electromagnetic Fields", "ELE203", 18, 22),
            ("EX116", "Signals and Systems", "ELE204", 25, 22),
            ("EX117", "Principles of Microeconomics", "ECO101", 27, 30)]:
            self._add_exam(code, name, course, d(days), d(days - 4), d(days - 2), "B302", cap)
        self.exams.append({"id": 99, "examCode": "EX099", "name": "Past Exam", "courseCode": "INF201", "dt": d(-5),
                           "reg": d(-9), "can": d(-7), "room": "A1", "capacity": 10, "status": "SCHEDULED"})
        self.regs = []
        self._next_reg = 1
        self._insert_reg(2, 2)
        self._insert_reg(13, 9)                      # Rahul holds the only seat of EX109

    def _add_exam(self, code, name, course, dt, reg, can, room, cap):
        self.exams.append({"id": self._next_exam, "examCode": code, "name": name, "courseCode": course, "dt": dt,
                           "reg": reg, "can": can, "room": room, "capacity": cap, "status": "SCHEDULED"})
        self._next_exam += 1
        return self.exams[-1]

    def _insert_reg(self, student, exam):
        self.regs.append({"registrationId": self._next_reg, "studentId": student, "examId": exam,
                          "status": "ACTIVE", "at": NOW()})
        self._next_reg += 1

    # helpers
    def _exam(self, eid):
        return next((e for e in self.exams if e["id"] == eid), None)

    def _is_enrolled(self, student_id, course_code, faculty, term="2026/2027 Semester 2"):
        return (student_id, course_code, faculty, term, "ACTIVE") in self.course_enrollments

    def _active(self, eid):
        return sum(1 for r in self.regs if r["examId"] == eid and r["status"] == "ACTIVE")

    def _view(self, e, student_id):
        left = e["capacity"] - self._active(e["id"])
        now = NOW()
        return {"id": e["id"], "examCode": e["examCode"], "name": e["name"], "courseCode": e["courseCode"],
                "dateTime": e["dt"].isoformat(), "registrationDeadline": e["reg"].isoformat(),
                "cancellationDeadline": e["can"].isoformat(), "room": e["room"], "capacity": e["capacity"],
                "status": e["status"], "registered": self._active(e["id"]), "placesRemaining": left,
                "canRegister": e["status"] == "SCHEDULED" and now <= e["reg"] and now < e["dt"] and left > 0,
                "registeredByMe": any(r["examId"] == e["id"] and r["studentId"] == student_id and r["status"] == "ACTIVE"
                                      for r in self.regs)}

    # users
    def ping(self):
        pass

    def get_user_by_email(self, email):
        return next((dict(u) for u in self.users if u["email"].lower() == email.lower()), None)

    def get_user_by_login(self, login_id):
        return next((dict(u) for u in self.users
                     if u["email"].lower() == login_id.lower()
                     or u["universityId"].lower() == login_id.lower()), None)

    def get_user(self, uid):
        u = next((u for u in self.users if u["userId"] == uid), None)
        return {k: v for k, v in u.items() if k != "passwordHash"} if u else None

    def get_password_hash(self, uid):
        u = next((u for u in self.users if u["userId"] == uid), None)
        return u["passwordHash"] if u else None

    def update_password(self, uid, password_hash):
        u = next((u for u in self.users if u["userId"] == uid), None)
        if not u:
            return False
        u["passwordHash"] = password_hash
        u["mustChangePassword"] = False
        return True

    def set_temporary_password(self, uid, password_hash):
        u = next((u for u in self.users if u["userId"] == uid
                  and u["role"] in ("STUDENT", "LECTURER", "FACULTY_MEMBER")
                  and u["status"] == "ACTIVE"), None)
        if not u:
            return False
        u["passwordHash"] = password_hash
        u["mustChangePassword"] = True
        return True

    def list_users(self, faculty=None, role=None):
        users = self.users
        if faculty is not None:
            users = [u for u in users if u["faculty"] == faculty]
        if role is not None:
            users = [u for u in users if u["role"] == role]
        return [{k: v for k, v in u.items() if k != "passwordHash"} for u in users]

    def create_account(self, name, email, role, faculty, password_hash, enrollment_year=None):
        if any(u["email"].lower() == email.lower() for u in self.users):
            raise RuleViolation("An account with that e-mail or university ID already exists.")
        uid = max(u["userId"] for u in self.users) + 1
        if role == "STUDENT":
            prefix = {"Informatics": "IN", "Mechanics": "ME", "Economics": "EN", "Electrical": "EL"}[faculty]
            year_suffix = enrollment_year % 100
            pattern = f"{prefix}{year_suffix:02d}-"
            numbers = [int(u["universityId"][len(pattern):]) for u in self.users
                       if u["universityId"].startswith(pattern)
                       and u["universityId"][len(pattern):].isdigit()]
            university_id = f"{pattern}{max(numbers, default=0) + 1:03d}"
        else:
            enrollment_year = None
            numbers = [int(u["universityId"].rsplit("-", 1)[-1]) for u in self.users
                       if u["universityId"].startswith("LEC-2026-")
                       and u["universityId"].rsplit("-", 1)[-1].isdigit()]
            university_id = f"LEC-2026-{max(numbers, default=0) + 1:03d}"
        user = {"userId": uid, "universityId": university_id, "name": name, "email": email,
                "role": role, "status": "ACTIVE", "faculty": faculty, "enrollmentYear": enrollment_year,
                "passwordHash": password_hash, "mustChangePassword": True}
        self.users.append(user)
        if role == "STUDENT":
            self.course_enrollments.update(
                (uid, course["courseCode"], course["faculty"], "2026/2027 Semester 2", "ACTIVE")
                for course in self.courses
                if course["semester"] == 2 and course["faculty"] == faculty
            )
        return {k: v for k, v in user.items() if k != "passwordHash"}

    def update_account(self, uid, name, email):
        user = next((u for u in self.users if u["userId"] == uid
                     and u["role"] in ("STUDENT", "LECTURER")), None)
        if not user:
            return None
        if any(u["userId"] != uid and u["email"].lower() == email.lower() for u in self.users):
            raise RuleViolation("An account with that e-mail already exists.")
        user.update(name=name, email=email)
        return {k: v for k, v in user.items() if k != "passwordHash"}

    def deactivate_account(self, uid):
        user = next((u for u in self.users if u["userId"] == uid
                     and u["role"] in ("STUDENT", "LECTURER")), None)
        if not user:
            return False
        user["status"] = "INACTIVE"
        return True

    def lecturer_setup_status(self):
        return self.lecturer_setup

    def list_course_lecturers(self):
        lecturers = {}
        for course in self.courses:
            key = (course["faculty"], course["lecturer"])
            account = next((u for u in self.users if u["userId"] == self.lecturer_assignments.get(course["courseCode"])), None)
            item = lecturers.setdefault(key, {
                "name": course["lecturer"], "faculty": course["faculty"],
                "universityId": account["universityId"] if account else None,
                "email": account["email"] if account else None,
                "role": account["role"] if account else None, "courses": [],
            })
            item["courses"].append({
                "courseCode": course["courseCode"], "courseName": course["courseName"],
                "semester": course["semester"],
            })
        return {"provisioned": self.lecturer_setup, "lecturers": list(lecturers.values())}

    def provision_course_lecturers(self, password_hash):
        if self.lecturer_setup:
            raise RuleViolation("Course lecturer accounts have already been provisioned.")
        instructors = {(course["faculty"], course["lecturer"]) for course in self.courses}
        accounts = []
        for faculty, name in sorted(instructors):
            matches = [u for u in self.users if u["name"].lower() == name.lower()
                       and u["faculty"] == faculty and u["role"] in ("LECTURER", "FACULTY_MEMBER")]
            if len(matches) > 1:
                raise RuleViolation(f"Multiple lecturer accounts match {name} in {faculty}.")
            if matches:
                account = matches[0]
                account["role"] = "LECTURER"
                account["passwordHash"] = password_hash
                account["mustChangePassword"] = True
            else:
                email = f"{name.lower().replace(' ', '-')}.{faculty.lower()}@lecturers.shikshana.edu"
                uid = max(u["userId"] for u in self.users) + 1
                numbers = [int(u["universityId"].rsplit("-", 1)[-1]) for u in self.users
                           if u["universityId"].startswith("LEC-2026-")
                           and u["universityId"].rsplit("-", 1)[-1].isdigit()]
                account = {
                    "userId": uid, "universityId": f"LEC-2026-{max(numbers, default=0) + 1:03d}",
                    "name": name, "email": email, "role": "LECTURER", "status": "ACTIVE",
                    "faculty": faculty, "enrollmentYear": None, "passwordHash": password_hash,
                    "mustChangePassword": True,
                }
                self.users.append(account)
            for course in self.courses:
                if course["faculty"] == faculty and course["lecturer"] == name:
                    self.lecturer_assignments[course["courseCode"]] = account["userId"]
            assigned_courses = [course for course in self.courses
                                if self.lecturer_assignments.get(course["courseCode"]) == account["userId"]]
            accounts.append({
                "name": name, "faculty": faculty, "universityId": account["universityId"],
                "email": account["email"], "role": account["role"],
                "courses": [{
                    "courseCode": course["courseCode"], "courseName": course["courseName"],
                    "semester": course["semester"],
                } for course in assigned_courses],
            })
        self.lecturer_setup = True
        return accounts

    def list_lecturer_courses(self, lecturer_id):
        return [{
            "courseCode": course["courseCode"], "courseName": course["courseName"],
            "faculty": course["faculty"], "semester": course["semester"], "credits": 6,
        } for course in self.courses if self.lecturer_assignments.get(course["courseCode"]) == lecturer_id]

    def get_lecturer_course(self, lecturer_id, course_code):
        course = next((c for c in self.courses if c["courseCode"] == course_code
                       and self.lecturer_assignments.get(course_code) == lecturer_id), None)
        if not course:
            return None
        return {
            "courseCode": course["courseCode"], "courseName": course["courseName"],
            "faculty": course["faculty"], "semester": course["semester"], "credits": 6,
        }

    def list_lecturer_course_students(self, lecturer_id, course_code):
        course = self.get_lecturer_course(lecturer_id, course_code)
        if not course or course["semester"] != 2:
            return []
        return [{
            "userId": user["userId"], "universityId": user["universityId"], "name": user["name"],
            "email": user["email"],
        } for user in self.users if user["role"] == "STUDENT" and user["status"] == "ACTIVE"
            and user["faculty"] == course["faculty"]
            and self._is_enrolled(user["userId"], course_code, course["faculty"])]

    def list_lecturer_course_details(self, lecturer_id, course_code):
        roster = self.list_lecturer_course_students(lecturer_id, course_code)
        students = {student["userId"]: student for student in roster}
        marks = [dict(mark) for mark in self.internal_marks if mark["courseCode"] == course_code]
        return {
            "students": roster,
            "marks": marks,
            "creditTests": _credit_test_summaries(
                [{
                    "studentId": student["userId"], "studentName": student["name"],
                    "universityId": student["universityId"], "courseCode": course_code,
                    "academicTerm": "2026/2027 Semester 2",
                } for student in roster],
                marks,
            ),
            "attendance": [dict(item) for item in self.course_attendance if item["courseCode"] == course_code],
            "assignments": [dict(item) for item in self.assignments if item["courseCode"] == course_code],
            "announcements": [dict(item) for item in self.announcements if item["courseCode"] == course_code],
        }

    def save_course_credit_score(
        self, lecturer_id, course_code, student_id, assessment, credit_score, academic_term
    ):
        course = self.get_lecturer_course(lecturer_id, course_code)
        if course is None or course["semester"] != 2:
            return False
        student = next((u for u in self.users if u["userId"] == student_id
                        and u["role"] == "STUDENT" and u["status"] == "ACTIVE"
                        and u["faculty"] == course["faculty"]
                        and self._is_enrolled(student_id, course_code, course["faculty"], academic_term)), None)
        if not student:
            return False
        row = next((mark for mark in self.internal_marks
                    if mark["studentId"] == student_id and mark["courseCode"] == course_code
                    and mark["assessment"] == assessment and mark["term"] == academic_term), None)
        item = {
            "id": row["id"] if row else len(self.internal_marks) + 1, "studentId": student_id,
            "universityId": student["universityId"], "studentName": student["name"],
            "courseCode": course_code, "faculty": course["faculty"], "assessment": assessment,
            "score": float(credit_score), "maxScore": 10.0, "creditScore": float(credit_score),
            "term": academic_term, "recordedAt": NOW().isoformat(),
        }
        if row:
            row["score"] = float(credit_score)
            row["maxScore"] = 10.0
            row["creditScore"] = float(credit_score)
            row["recordedAt"] = NOW().isoformat()
        else:
            self.internal_marks.append(item)
        return True

    def save_course_class_attendance(self, lecturer_id, course_code, attendance_date, records):
        course = self.get_lecturer_course(lecturer_id, course_code)
        if course is None or course["semester"] != 2:
            return False
        roster = {student["userId"]: student for student in self.list_lecturer_course_students(lecturer_id, course_code)}
        if any(record["studentId"] not in roster for record in records):
            return False
        for record in records:
            old = next((item for item in self.course_attendance if
                        item["studentId"] == record["studentId"] and item["courseCode"] == course_code
                        and item["date"] == attendance_date.isoformat()), None)
            item = {
                "studentId": record["studentId"], "universityId": roster[record["studentId"]]["universityId"],
                "studentName": roster[record["studentId"]]["name"], "courseCode": course_code,
                "date": attendance_date.isoformat(), "status": record["status"],
            }
            if old:
                old.update(item)
            else:
                self.course_attendance.append(item)
        return True

    def create_course_assignment(self, lecturer_id, course_code, title, instructions, due_date, max_points):
        course = self.get_lecturer_course(lecturer_id, course_code)
        if not course or course["semester"] != 2:
            return None
        item = {
            "id": len(self.assignments) + 1, "title": title, "instructions": instructions,
            "dueDate": due_date.isoformat(), "maxPoints": float(max_points), "createdAt": NOW().isoformat(),
            "courseCode": course_code, "courseName": course["courseName"], "faculty": course["faculty"],
        }
        self.assignments.append(item)
        return item["id"]

    def create_course_announcement(self, lecturer_id, course_code, title, message):
        course = self.get_lecturer_course(lecturer_id, course_code)
        if not course or course["semester"] != 2:
            return None
        item = {
            "id": len(self.announcements) + 1, "title": title, "message": message,
            "postedAt": NOW().isoformat(), "courseCode": course_code,
            "courseName": course["courseName"], "faculty": course["faculty"],
        }
        self.announcements.append(item)
        return item["id"]

    def list_student_learning(self, student_id):
        student = next((u for u in self.users if u["userId"] == student_id), None)
        if not student:
            return {"marks": [], "assignments": [], "announcements": []}
        enrolled = {
            (course_code, faculty, term)
            for enrolled_student, course_code, faculty, term, status in self.course_enrollments
            if enrolled_student == student_id and status == "ACTIVE"
        }
        marks = [
            dict(mark) for mark in self.internal_marks
            if mark["studentId"] == student_id
            and (mark["courseCode"], mark["faculty"], mark["term"]) in enrolled
        ]
        course_by_code = {course["courseCode"]: course for course in self.courses}
        credit_test_roster = [{
            "studentId": student_id, "studentName": student["name"],
            "universityId": student["universityId"], "courseCode": course_code,
            "courseName": course_by_code[course_code]["courseName"], "academicTerm": term,
        } for course_code, faculty, term in enrolled
            if course_code in course_by_code and course_by_code[course_code]["semester"] == 2]
        return {
            "marks": marks,
            "creditTests": _credit_test_summaries(credit_test_roster, marks),
            "assignments": [dict(item) for item in self.assignments
                            if (item["courseCode"], item["faculty"], "2026/2027 Semester 2") in enrolled],
            "announcements": [dict(item) for item in self.announcements
                              if (item["courseCode"], item["faculty"], "2026/2027 Semester 2") in enrolled],
        }

    def list_student_class_attendance(self, student_id):
        return [dict(item) for item in self.course_attendance if item["studentId"] == student_id]

    # academic records
    def get_course(self, course_code, faculty=None):
        return next((dict(course) for course in self.courses
                     if course["courseCode"].upper() == course_code.upper()
                     and (faculty is None or course["faculty"] == faculty)), None)

    def list_attendance(self, student_id):
        return list(self.attendance.get(student_id, []))

    def list_admin_attendance(self):
        student_rows = []
        user_by_id = {u["userId"]: u for u in self.users}
        for student_id, records in self.attendance.items():
            student = user_by_id[student_id]
            for record in records:
                student_rows.append({
                    **record, "id": len(student_rows) + 1, "studentId": student_id,
                    "universityId": student["universityId"],
                    "studentName": student["name"], "email": student["email"], "faculty": student["faculty"],
                    "courseCode": record["courseCode"], "courseName": record["courseName"],
                    "term": record["term"],
                })
        return {"studentAttendance": student_rows, "workAttendance": list(self.work_attendance),
                "classAttendance": list(self.class_attendance)}

    def save_student_attendance(self, student_id, course_code, term, attended, total):
        student = next((u for u in self.users if u["userId"] == student_id and u["role"] == "STUDENT"), None)
        course = self.get_course(course_code)
        semester = int(term[-1])
        if not student or not course or student["faculty"] != course["faculty"] or course["semester"] != semester:
            return False
        records = self.attendance.setdefault(student_id, [])
        row = next((a for a in records if a["courseCode"] == course_code and a["term"] == term), None)
        if row:
            row.update(attended=attended, total=total)
        else:
            records.append({"courseCode": course_code, "courseName": course["courseName"], "semester": semester,
                            "attended": attended, "total": total, "term": term})
        return True

    def save_lecturer_work_attendance(self, lecturer_id, work_date, status, notes, recorded_by):
        lecturer = next((u for u in self.users if u["userId"] == lecturer_id and u["role"] == "LECTURER"), None)
        if not lecturer:
            return False
        row = next((r for r in self.work_attendance
                    if r["lecturerId"] == lecturer_id and r["date"] == work_date.isoformat()), None)
        item = {"id": row["id"] if row else len(self.work_attendance) + 1, "lecturerId": lecturer_id,
                "lecturerName": lecturer["name"], "email": lecturer["email"], "faculty": lecturer["faculty"],
                "date": work_date.isoformat(), "status": status, "notes": notes}
        if row:
            row.update(item)
        else:
            self.work_attendance.append(item)
        return True

    def save_lecturer_class_attendance(self, lecturer_id, class_id, class_date, status, recorded_by):
        lecturer = next((u for u in self.users if u["userId"] == lecturer_id and u["role"] == "LECTURER"), None)
        scheduled_class = next((t for t in self.timetable if t["id"] == class_id), None)
        if not lecturer or not scheduled_class or lecturer["faculty"] != scheduled_class["faculty"]:
            return False
        row = next((r for r in self.class_attendance
                    if r["classId"] == class_id and r["date"] == class_date.isoformat()), None)
        item = {"id": row["id"] if row else len(self.class_attendance) + 1, "lecturerId": lecturer_id,
                "lecturerName": lecturer["name"], "email": lecturer["email"], "faculty": lecturer["faculty"],
                "classId": class_id, "courseCode": scheduled_class["code"],
                "courseName": scheduled_class["courseName"], "date": class_date.isoformat(), "status": status}
        if row:
            row.update(item)
        else:
            self.class_attendance.append(item)
        return True

    def list_timetable(self, faculty=None):
        return [dict(item) for item in self.timetable if faculty is None or item["faculty"] == faculty]

    def create_timetable_class(self, course_code, day, slot, class_type, room, created_by, faculty=None):
        course = self.get_course(course_code, faculty)
        if not course:
            return None
        if any(item["faculty"] == course["faculty"] and item["day"] == day and item["slot"] == slot
               for item in self.timetable):
            raise RuleViolation("That faculty already has a class scheduled in this time slot.")
        item = {"id": self._next_timetable_id, "code": course_code, "courseName": course["courseName"],
                "faculty": course["faculty"], "lecturer": course["lecturer"], "day": day, "slot": slot,
                "type": class_type, "room": room}
        self._next_timetable_id += 1
        self.timetable.append(item)
        return item

    def delete_timetable_class(self, class_id, faculty=None):
        item = next((item for item in self.timetable
                     if item["id"] == class_id and (faculty is None or item["faculty"] == faculty)), None)
        if not item:
            return False
        self.timetable.remove(item)
        return True

    # exams
    def list_exams(self, student_id=None, faculty=None, lecturer_id=None):
        exams = sorted(self.exams, key=lambda e: e["dt"])
        if faculty is not None:
            courses = {course["courseCode"]: course for course in self.courses}
            exams = [
                exam for exam in exams
                if exam["courseCode"] in courses
                and courses[exam["courseCode"]]["faculty"] == faculty
            ]
        elif lecturer_id is not None:
            assigned_courses = {
                course_code for course_code, assigned_lecturer in self.lecturer_assignments.items()
                if assigned_lecturer == lecturer_id
            }
            exams = [exam for exam in exams if exam["courseCode"] in assigned_courses]
        return [self._view(e, student_id) for e in exams]

    def lecturer_teaches_course(self, lecturer_id, course_code):
        return self.lecturer_assignments.get(course_code) == lecturer_id

    def lecturer_owns_exam(self, lecturer_id, exam_id):
        exam = self._exam(exam_id)
        return bool(exam and self.lecturer_teaches_course(lecturer_id, exam["courseCode"]))

    def create_exam(self, d):
        e = self._add_exam(f"EX{104 + self._next_exam}", d["name"], d["courseCode"], d["dateTime"],
                           d["registrationDeadline"], d["cancellationDeadline"], d["room"], d["capacity"])
        return self._view(e, None)

    def cancel_exam(self, eid):
        e = self._exam(eid)
        if not e:
            return None
        if e["status"] != "SCHEDULED":
            raise RuleViolation("Only a scheduled exam can be cancelled.")
        e["status"] = "CANCELLED"
        return self._view(e, None)

    def reopen_exam(self, eid):
        e = self._exam(eid)
        if not e:
            return None
        if e["status"] != "CANCELLED" or e["dt"] <= NOW():
            raise RuleViolation("Only a cancelled exam that has not started yet can be reopened.")
        e["status"] = "SCHEDULED"
        return self._view(e, None)

    # registrations
    def list_registrations(self, student_id):
        out = []
        for r in sorted((r for r in self.regs if r["studentId"] == student_id), key=lambda r: r["at"], reverse=True):
            e = self._exam(r["examId"])
            out.append({"registrationId": r["registrationId"], "status": r["status"], "registeredAt": r["at"].isoformat(),
                        "examId": e["id"], "examCode": e["examCode"], "name": e["name"], "courseCode": e["courseCode"],
                        "dateTime": e["dt"].isoformat(), "cancellationDeadline": e["can"].isoformat(), "room": e["room"],
                        "examStatus": e["status"],
                        "canCancel": r["status"] == "ACTIVE" and e["status"] == "SCHEDULED" and NOW() <= e["can"] and NOW() < e["dt"]})
        return out

    def register(self, student_id, exam_id):
        e = self._exam(exam_id)
        if not e:
            raise RuleViolation("Exam not found.")
        student = self.get_user(student_id)
        course = self.get_course(e["courseCode"])
        if not student or not course or course["faculty"] != student["faculty"]:
            raise RuleViolation("This exam is not for a course in your faculty.")
        if e["status"] != "SCHEDULED":
            raise RuleViolation("This exam is not available.")
        if NOW() > e["reg"]:
            raise RuleViolation("Registration deadline has passed.")
        existing = next((r for r in self.regs if r["studentId"] == student_id and r["examId"] == exam_id), None)
        if existing and existing["status"] == "ACTIVE":
            raise RuleViolation("You are already registered.")
        if self._active(exam_id) >= e["capacity"]:
            raise RuleViolation("No seats are available.")
        if existing:
            existing["status"], existing["at"] = "ACTIVE", NOW()
        else:
            self._insert_reg(student_id, exam_id)
        return "Registration successful."

    def cancel_registration(self, student_id, exam_id):
        e = self._exam(exam_id)
        r = next((r for r in self.regs if r["studentId"] == student_id and r["examId"] == exam_id and r["status"] == "ACTIVE"), None)
        if not e or not r:
            raise RuleViolation("No active registration was found.")
        if NOW() > e["can"]:
            raise RuleViolation("Cancellation deadline has passed.")
        r["status"] = "CANCELLED"
        return "Registration cancelled successfully."
