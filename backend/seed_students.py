"""Add student accounts to SQLite (passwords are stored hashed, never as plain text).

  py backend/seed_students.py                     adds 14 built-in sample students across four faculties
  py backend/seed_students.py my_students.csv     adds the students listed in a CSV file
  add  --password SomePassword  to override the default Student@123 password

CSV columns: name, email, faculty, and optional university_id or enrollment_year.
A file called new_student_logins_<date>.csv is written with each student's initial password.
Students must change it at first login. Delete the file after handing out credentials.
Students that already exist (same e-mail or university ID) are skipped.
"""
import argparse
import csv
import datetime
import re
import sys

from werkzeug.security import generate_password_hash

from config import Config
from password_policy import DEFAULT_PASSWORDS
from repository import SQLiteRepo

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
STUDENT_ID_RE = re.compile(r"^(IN|ME|EN|EL)(\d{2})-(\d+)$")
FACULTIES = ("Informatics", "Mechanics", "Economics", "Electrical")
FACULTY_ID_PREFIXES = {
    "Informatics": "IN",
    "Mechanics": "ME",
    "Economics": "EN",
    "Electrical": "EL",
}
LEGACY_CSV_FACULTIES = {
    "aarav.sharma@example.edu": "Informatics",
    "priya.nair@example.edu": "Mechanics",
    "rahul.verma@example.edu": "Economics",
    "andru.alwin@students.edu": "Economics",
    "christo.tuke@students.edu": "Electrical",
    "nithin.tuke@students.edu": "Mechanics",
    "sai.prasad@students.edu": "Economics",
}

SAMPLE = [
    ("Aarav Sharma", "aarav.sharma@example.edu", "Informatics"),
    ("Priya Nair", "priya.nair@example.edu", "Mechanics"),
    ("Rahul Verma", "rahul.verma@example.edu", "Economics"),
    ("Ananya Iyer", "ananya.iyer@example.edu", "Electrical"),
    ("Karthik Reddy", "karthik.reddy@example.edu", "Informatics"),
    ("Sneha Patel", "sneha.patel@example.edu", "Mechanics"),
    ("Rohan Mehta", "rohan.mehta@example.edu", "Economics"),
    ("Divya Menon", "divya.menon@example.edu", "Electrical"),
    ("Arjun Singh", "arjun.singh@example.edu", "Informatics"),
    ("Kavya Rao", "kavya.rao@example.edu", "Mechanics"),
    ("Andru Alwin", "andru.alwin@students.edu", "Economics"),
    ("Christo Tuke", "christo.tuke@students.edu", "Electrical"),
    ("Nithin", "nithin.tuke@students.edu", "Mechanics"),
    ("Sai Prasad", "sai.prasad@students.edu", "Economics"),
]


def clean(name, email, uid, faculty, where, enrollment_year=None):
    name, email, uid = (name or "").strip(), (email or "").strip().lower(), (uid or "").strip() or None
    faculty = (faculty or "").strip()
    if enrollment_year in (None, ""):
        legacy_year = re.match(r"^STU-(20\d{2})-", uid or "")
        formatted_year = STUDENT_ID_RE.match(uid or "")
        enrollment_year = (legacy_year.group(1) if legacy_year else
                           str(2000 + int(formatted_year.group(2))) if formatted_year else
                           str(datetime.date.today().year))
    try:
        enrollment_year = int(enrollment_year)
    except (TypeError, ValueError):
        raise ValueError(f"{where}: enrollment year must be a year from 2000 to 2099")
    if not 2000 <= enrollment_year <= 2099:
        raise ValueError(f"{where}: enrollment year must be a year from 2000 to 2099")
    if not name or len(name) > 120:
        raise ValueError(f"{where}: name is required (up to 120 characters)")
    if not EMAIL_RE.match(email) or len(email) > 255:
        raise ValueError(f"{where}: '{email}' is not a valid e-mail address")
    if uid and len(uid) > 30:
        raise ValueError(f"{where}: university_id is longer than 30 characters")
    if faculty not in FACULTIES:
        raise ValueError(f"{where}: faculty must be one of {', '.join(FACULTIES)}")
    return {"name": name, "email": email, "uid": uid, "faculty": faculty,
            "enrollment_year": enrollment_year}


def load_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        students, seen = [], set()
        for line, row in enumerate(reader, start=2):
            row = {(k or "").strip().lower(): v for k, v in row.items()}
            if not any((v or "").strip() for v in row.values()):
                continue                                          # blank line
            email = row.get("email")
            faculty = row.get("faculty") or LEGACY_CSV_FACULTIES.get((email or "").strip().lower())
            s = clean(
                row.get("name"), email, row.get("university_id"), faculty, f"line {line}",
                row.get("enrollment_year"),
            )
            if s["email"] in seen:
                raise ValueError(f"line {line}: {s['email']} appears twice in the file")
            seen.add(s["email"])
            students.append(s)
    if not students:
        raise ValueError("the CSV file has no students (needs a header row: name,email,faculty)")
    return students


def assign_ids(students, existing_ids):
    """Assign faculty, enrollment-year, and sequence IDs such as EN26-001."""
    maxima = {}
    for university_id in existing_ids:
        match = STUDENT_ID_RE.fullmatch(university_id)
        if match:
            key = (match.group(1), int(match.group(2)))
            maxima[key] = max(maxima.get(key, 0), int(match.group(3)))
    for s in students:
        prefix = FACULTY_ID_PREFIXES[s["faculty"]]
        year_suffix = s["enrollment_year"] % 100
        key = (prefix, year_suffix)
        maxima[key] = maxima.get(key, 0) + 1
        s["uid"] = f"{prefix}{year_suffix:02d}-{maxima[key]:03d}"


def main():
    parser = argparse.ArgumentParser(description="Add student accounts.")
    parser.add_argument("csv", nargs="?", help="optional CSV file with columns name,email,faculty[,university_id,enrollment_year]")
    parser.add_argument("--password", help="override the default Student@123 password")
    args = parser.parse_args()

    try:
        students = load_csv(args.csv) if args.csv else [clean(n, e, None, faculty, "sample") for n, e, faculty in SAMPLE]
    except (ValueError, OSError) as exc:
        sys.exit(f"Problem with the student list: {exc}")
    if args.password is not None and len(args.password) < 8:
        sys.exit("Use a password of at least 8 characters.")

    added, skipped = [], []
    repo = SQLiteRepo(Config.DATABASE_PATH)
    with repo._connect() as conn:
        existing = [r[0] for r in conn.execute("SELECT university_id FROM users")]
        assign_ids(students, existing)
        for s in students:
            password = args.password if args.password is not None else DEFAULT_PASSWORDS["STUDENT"]
            row = conn.execute(
                """INSERT INTO users
                     (university_id, full_name, email, password_hash, user_role, faculty,
                      enrollment_year, must_change_password)
                   VALUES (%s, %s, %s, %s, 'STUDENT', %s, %s, TRUE)
                   ON CONFLICT DO NOTHING RETURNING user_id""",
                (s["uid"], s["name"], s["email"], generate_password_hash(password), s["faculty"],
                 s["enrollment_year"])).fetchone()
            if row:
                conn.execute(
                    """INSERT INTO course_enrollments
                         (student_id, course_code, faculty, academic_term)
                       SELECT %s, course_code, faculty, '2026/2027 Semester 2'
                         FROM courses WHERE faculty = %s AND semester = 2
                       ON CONFLICT (student_id, course_code, academic_term) DO NOTHING""",
                    (row[0], s["faculty"]),
                )
            (added if row else skipped).append({**s, "password": password})

    print(f"Added {len(added)} student(s); skipped {len(skipped)} that already exist.")
    for s in added:
        print(f"  {s['uid']:<14} {s['name']:<22} {s['email']}")
    for s in skipped:
        print(f"  skipped: {s['email']} (e-mail or university ID already in the database)")
    if added:
        out = f"new_student_logins_{datetime.datetime.now():%Y%m%d_%H%M%S}.csv"
        with open(out, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["name", "email", "university_id", "faculty", "enrollment_year", "initial_password"])
            w.writerows([[s["name"], s["email"], s["uid"], s["faculty"], s["enrollment_year"],
                          s["password"]] for s in added])
        print(f"\nLogins saved in {out}. Require students to change their password at first login, then delete that file.")


if __name__ == "__main__":
    main()
