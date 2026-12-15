from werkzeug.security import check_password_hash

from init_db import PASSWORD_MIGRATION_KEY, apply_default_password_migration
from password_policy import DEFAULT_PASSWORDS


class QueryResult:
    def __init__(self, rows=()):
        self.rows = list(rows)

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows


class MigrationConnection:
    def __init__(self):
        self.users = [
            {"user_id": 1, "user_role": "STUDENT", "password_hash": "old", "must_change_password": False},
            {"user_id": 2, "user_role": "LECTURER", "password_hash": "old", "must_change_password": False},
            {"user_id": 3, "user_role": "FACULTY_MEMBER", "password_hash": "old", "must_change_password": False},
            {"user_id": 4, "user_role": "ADMINISTRATIVE_STAFF", "password_hash": "old", "must_change_password": False},
        ]
        self.migrations = set()

    def execute(self, query, params=()):
        if query.startswith("SELECT 1 FROM password_policy_migrations"):
            return QueryResult([(1,)] if params[0] in self.migrations else [])
        if query.startswith("SELECT user_id, user_role FROM users"):
            return QueryResult([(user["user_id"], user["user_role"]) for user in self.users])
        if query.startswith("UPDATE users"):
            password_hash, user_id = params
            user = next(user for user in self.users if user["user_id"] == user_id)
            user["password_hash"] = password_hash
            user["must_change_password"] = True
            return QueryResult()
        if query.startswith("INSERT INTO password_policy_migrations"):
            self.migrations.add(params[0])
            return QueryResult()
        raise AssertionError(f"Unexpected migration query: {query}")


def test_role_password_migration_requires_change_once_and_preserves_later_passwords():
    conn = MigrationConnection()

    assert apply_default_password_migration(conn) == 4
    for user in conn.users:
        assert check_password_hash(user["password_hash"], DEFAULT_PASSWORDS[user["user_role"]])
        assert user["must_change_password"] is True
    assert PASSWORD_MIGRATION_KEY in conn.migrations

    conn.users[0]["password_hash"] = "user-changed-password"
    conn.users[0]["must_change_password"] = False
    assert apply_default_password_migration(conn) == 0
    assert conn.users[0]["password_hash"] == "user-changed-password"
    assert conn.users[0]["must_change_password"] is False
