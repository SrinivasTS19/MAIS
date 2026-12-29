import sqlite3
from contextlib import closing

import pytest

from container_entrypoint import initialize_sample_database


def make_database(path, *, populated=False):
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE sample_records (value TEXT)")
        if populated:
            conn.execute("INSERT INTO sample_records VALUES ('keep me')")
        conn.commit()


def test_missing_database_is_initialized_from_sample_seed(tmp_path):
    seed = tmp_path / "seed.sqlite3"
    target = tmp_path / "volume" / "shikshana.sqlite3"
    make_database(seed, populated=True)

    assert initialize_sample_database(seed, target) is True
    with closing(sqlite3.connect(target)) as conn:
        assert conn.execute("SELECT value FROM sample_records").fetchone() == ("keep me",)


def test_empty_schema_database_is_initialized_from_sample_seed(tmp_path):
    seed = tmp_path / "seed.sqlite3"
    target = tmp_path / "shikshana.sqlite3"
    make_database(seed, populated=True)
    make_database(target)
    with closing(sqlite3.connect(target)) as conn:
        conn.execute(
            "CREATE TABLE password_policy_migrations (migration_key TEXT PRIMARY KEY)"
        )
        conn.execute(
            "INSERT INTO password_policy_migrations VALUES ('role-based-default-passwords-v1')"
        )
        conn.commit()

    assert initialize_sample_database(seed, target) is True
    with closing(sqlite3.connect(target)) as conn:
        assert conn.execute("SELECT value FROM sample_records").fetchone() == ("keep me",)


def test_populated_database_is_preserved_on_redeploy(tmp_path):
    seed = tmp_path / "seed.sqlite3"
    target = tmp_path / "shikshana.sqlite3"
    make_database(seed, populated=True)
    make_database(target, populated=True)
    original = target.read_bytes()

    assert initialize_sample_database(seed, target) is False
    assert target.read_bytes() == original


def test_corrupt_database_is_not_overwritten(tmp_path):
    seed = tmp_path / "seed.sqlite3"
    target = tmp_path / "shikshana.sqlite3"
    make_database(seed, populated=True)
    target.write_bytes(b"not a sqlite database")

    with pytest.raises(RuntimeError, match="Could not inspect the existing database"):
        initialize_sample_database(seed, target)
    assert target.read_bytes() == b"not a sqlite database"
