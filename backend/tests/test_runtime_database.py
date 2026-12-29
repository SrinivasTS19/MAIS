import sqlite3
from contextlib import closing

from app import create_app, prepare_runtime_database


def make_database(path, value="demo-row"):
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("CREATE TABLE sample_records (value TEXT)")
        if value is not None:
            conn.execute("INSERT INTO sample_records VALUES (?)", (value,))
        conn.commit()


def test_missing_runtime_database_is_seeded(tmp_path):
    seed = tmp_path / "seed.sqlite3"
    target = tmp_path / "runtime" / "shikshana.sqlite3"
    make_database(seed, "synthetic")

    assert prepare_runtime_database(seed, target) is True
    with closing(sqlite3.connect(target)) as conn:
        assert conn.execute("SELECT value FROM sample_records").fetchone() == ("synthetic",)


def test_empty_file_runtime_database_is_seeded(tmp_path):
    seed = tmp_path / "seed.sqlite3"
    target = tmp_path / "shikshana.sqlite3"
    make_database(seed, "synthetic")
    target.write_bytes(b"")

    assert prepare_runtime_database(seed, target) is True
    with closing(sqlite3.connect(target)) as conn:
        assert conn.execute("SELECT value FROM sample_records").fetchone() == ("synthetic",)


def test_existing_runtime_database_is_preserved(tmp_path):
    seed = tmp_path / "seed.sqlite3"
    target = tmp_path / "shikshana.sqlite3"
    make_database(seed, "seed-value")
    make_database(target, "updated-value")

    assert prepare_runtime_database(seed, target) is False
    with closing(sqlite3.connect(target)) as conn:
        assert conn.execute("SELECT value FROM sample_records").fetchone() == ("updated-value",)


def test_same_seed_and_target_path_is_noop(tmp_path):
    db = tmp_path / "shikshana.sqlite3"
    make_database(db, "local")

    assert prepare_runtime_database(db, db) is False


def test_create_app_seeds_demo_db_when_enabled(tmp_path):
    from config import SEED_DATABASE_PATH

    target = tmp_path / "vercel_tmp" / "shikshana.sqlite3"
    app = create_app(
        config={
            "SEED_DATABASE_PATH": SEED_DATABASE_PATH,
            "SEED_DATABASE_ON_START": True,
            "DATABASE_PATH": target,
            "TESTING": True,
        }
    )
    client = app.test_client()
    assert client.get("/api/health").status_code == 200
    assert target.exists()
    with closing(sqlite3.connect(target)) as conn:
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        course_count = conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
        exam_count = conn.execute("SELECT COUNT(*) FROM exams").fetchone()[0]
    assert user_count > 0
    assert course_count > 0
    assert exam_count > 0
