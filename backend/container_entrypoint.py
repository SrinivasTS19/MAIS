"""Prepare the persistent database from the bundled demo seed, then run Flask."""
import os
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from config import Config
import init_db


def _contains_application_data(database_path):
    if not database_path.exists() or database_path.stat().st_size == 0:
        return False

    try:
        with closing(sqlite3.connect(str(database_path))) as conn:
            tables = [
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' "
                    "AND name NOT LIKE 'sqlite_%'"
                )
            ]
            for table in tables:
                if table == "password_policy_migrations":
                    continue
                quoted_table = table.replace('"', '""')
                if conn.execute(
                    f'SELECT 1 FROM "{quoted_table}" LIMIT 1'
                ).fetchone():
                    return True
    except sqlite3.DatabaseError as exc:
        raise RuntimeError(
            f"Could not inspect the existing database at {database_path}."
        ) from exc

    return False


def initialize_sample_database(seed_path, database_path):
    """Copy the bundled seed only when the persistent database has no app data."""
    seed_path = Path(seed_path)
    database_path = Path(database_path)
    if not seed_path.is_file() or seed_path.stat().st_size == 0:
        raise RuntimeError(f"The bundled sample database is missing: {seed_path}")

    if _contains_application_data(database_path):
        return False

    database_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = database_path.with_name(database_path.name + ".seed-tmp")
    try:
        shutil.copyfile(seed_path, temporary_path)
        os.replace(temporary_path, database_path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(database_path) + suffix)
        if sidecar.exists():
            sidecar.unlink()
    return True


def main():
    project_dir = Path(__file__).resolve().parents[1]
    seed_path = project_dir / "seed" / "shikshana.sqlite3"
    seeded = initialize_sample_database(seed_path, Config.DATABASE_PATH)
    print(
        "Initialized database from bundled sample data."
        if seeded
        else "Preserving existing database data."
    )
    init_db.main()
    os.execvp(
        "gunicorn",
        [
            "gunicorn",
            "--chdir",
            "backend",
            "--bind",
            "0.0.0.0:5000",
            "--workers",
            "2",
            "--threads",
            "4",
            "wsgi:app",
        ],
    )


if __name__ == "__main__":
    main()
