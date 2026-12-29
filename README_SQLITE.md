# SHIKSHANA — Local SQLite Setup

This project uses Python's built-in `sqlite3` module and has no PostgreSQL service or runtime driver. The file at `data/shikshana.sqlite3` contains the complete synthetic evaluation dataset (41 accounts, 64 courses, 19 exams, 8 registrations, 36 timetable classes, 92 enrollments, and 184 attendance records).

## Run locally (Windows PowerShell)

From this project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
py backend\init_db.py
py backend\app.py
```

Open **http://127.0.0.1:5000**. The app serves its pages and API from one address. `DATABASE_PATH` can be set in `.env` to select another SQLite file. The default locally is `data\shikshana.sqlite3`.

Role defaults are `Student@123`, `Lecturer@123`, and `Admin@123`. Most seeded accounts require setting a new 8-character alphanumeric password on first login. The administrator signs in with role **Administrative Staff** and faculty **Administration**. See [DEMO_CREDENTIALS.txt](./DEMO_CREDENTIALS.txt) for the full synthetic account list.

## Database and tests

- SQLite schema: `backend\sqlite_schema.sql`.
- Main demo data file: `data\shikshana.sqlite3`.
- `py backend\init_db.py` is safe to rerun and preserves existing accounts and data.
- Add students from a CSV with `py backend\seed_students.py roster.csv`.
- Run tests with `py -m pytest` from the `backend` folder, or `py -m pytest backend\tests` from the project root.

Exam registration rules are enforced in the SQLite repository and by table constraints/triggers.

## Deploying to Vercel

For Vercel deployment instructions and serverless SQLite behavior, see [README_VERCEL.md](./README_VERCEL.md).
