"""Initialize the SQLite schema and apply one-time data migrations.

    py backend\\init_db.py

Safe to rerun: existing data is preserved and migrations are applied only as needed.
"""
import pathlib
import sqlite3

from werkzeug.security import generate_password_hash

from config import Config
from password_policy import DEFAULT_PASSWORDS

PASSWORD_MIGRATION_KEY = "role-based-default-passwords-v1"


def apply_default_password_migration(conn):
    if conn.execute(
        "SELECT 1 FROM password_policy_migrations WHERE migration_key = ?",
        (PASSWORD_MIGRATION_KEY,),
    ).fetchone():
        return 0

    users = conn.execute("SELECT user_id, user_role FROM users").fetchall()
    password_hashes = {
        role: generate_password_hash(password)
        for role, password in DEFAULT_PASSWORDS.items()
    }
    for user_id, role in users:
        if role not in password_hashes:
            raise RuntimeError(f"No default password is configured for role {role!r}.")
        conn.execute(
            """UPDATE users
                  SET password_hash = ?, must_change_password = 1
                WHERE user_id = ?""",
            (password_hashes[role], user_id),
        )
    conn.execute(
        "INSERT INTO password_policy_migrations (migration_key) VALUES (?)",
        (PASSWORD_MIGRATION_KEY,),
    )
    return len(users)


def apply_credit_score_migration(conn):
    columns = {row[1] for row in conn.execute("PRAGMA table_info(course_internal_marks)")}
    if "credit_score" not in columns:
        conn.execute(
            """ALTER TABLE course_internal_marks
               ADD COLUMN credit_score NUMERIC CHECK (credit_score BETWEEN 0 AND 30)"""
        )
    schema = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'course_internal_marks'"
    ).fetchone()[0]
    normalized_schema = "".join(schema.lower().split())
    if "credit_scorebetween16and30" in normalized_schema:
        conn.execute(
            """CREATE TABLE course_internal_marks_credit_migration (
                mark_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                lecturer_id INTEGER NOT NULL,
                course_code TEXT NOT NULL,
                faculty TEXT NOT NULL,
                assessment_name TEXT NOT NULL,
                score NUMERIC NOT NULL CHECK (score >= 0),
                max_score NUMERIC NOT NULL CHECK (max_score > 0 AND score <= max_score),
                credit_score NUMERIC CHECK (credit_score BETWEEN 0 AND 30),
                academic_term TEXT NOT NULL,
                recorded_at TIMESTAMPTZ NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')),
                UNIQUE (student_id, course_code, assessment_name, academic_term),
                FOREIGN KEY (student_id, faculty) REFERENCES users (user_id, faculty) ON DELETE CASCADE,
                FOREIGN KEY (lecturer_id, faculty) REFERENCES users (user_id, faculty),
                FOREIGN KEY (course_code, faculty) REFERENCES courses (course_code, faculty)
            )"""
        )
        mark_count = conn.execute(
            "SELECT COUNT(*) FROM course_internal_marks"
        ).fetchone()[0]
        conn.execute(
            """INSERT INTO course_internal_marks_credit_migration
                 (mark_id, student_id, lecturer_id, course_code, faculty, assessment_name,
                  score, max_score, credit_score, academic_term, recorded_at)
               SELECT mark_id, student_id, lecturer_id, course_code, faculty, assessment_name,
                      score, max_score, MIN(30, MAX(0, ROUND(score * 30.0 / max_score))),
                      academic_term, recorded_at
                 FROM course_internal_marks"""
        )
        conn.execute("DROP TABLE course_internal_marks")
        conn.execute(
            "ALTER TABLE course_internal_marks_credit_migration RENAME TO course_internal_marks"
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS idx_course_internal_marks_student
                 ON course_internal_marks (student_id, academic_term)"""
        )
        return mark_count
    updated = conn.execute(
        """UPDATE course_internal_marks
              SET credit_score = MIN(30, MAX(0, ROUND(score * 30.0 / max_score)))
            WHERE credit_score IS NULL"""
    )
    return updated.rowcount


def main():
    Config.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    schema = (pathlib.Path(__file__).parent / "sqlite_schema.sql").read_text(encoding="utf-8")
    conn = sqlite3.connect(Config.DATABASE_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(schema)
        credit_scores_migrated = apply_credit_score_migration(conn)
        migrated_count = apply_default_password_migration(conn)
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    print(f"SQLite database ready: {Config.DATABASE_PATH} ({user_count} account(s)).")
    if migrated_count:
        print(
            f"Role-based default passwords set for {migrated_count} account(s); "
            "password change is required at first login."
        )
    if credit_scores_migrated:
        print(f"Credit scores calculated for {credit_scores_migrated} existing mark(s).")


if __name__ == "__main__":
    main()
