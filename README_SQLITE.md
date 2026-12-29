# SHIKSHANA — SQLite and Debian Docker

This backup is independent of the original project. It uses Python's built-in `sqlite3` module and has no PostgreSQL service or runtime driver. The file at `data/shikshana.sqlite3` contains the merged database. Docker rows win conflicts on account and record keys; local-only rows are retained, and IDs are remapped where needed to keep foreign keys valid.

## Run locally (Windows PowerShell)

From this project folder:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
py backend\init_db.py
py backend\app.py
```

Open **http://127.0.0.1:5000**. The app serves its pages and API from one address. `DATABASE_PATH` can be set in `.env` to select another SQLite file. The default is `data\shikshana.sqlite3`.

The database contains accounts from both PostgreSQL sources. Role defaults are `Student@123`, `Lecturer@123`, and `Admin@123`; first login requires setting a new 8-character alphanumeric password. The administrator signs in with role **Administrative Staff** and faculty **Administration**. Refer to `DEMO_CREDENTIALS.txt` for the account inventory.

## Run with Docker Compose (Windows PowerShell)

Docker builds a Debian-based Python image and exposes the app on port 5002. The default image includes the sample SQLite database as a first-start seed. The local Compose overlay mounts the project database at `/data`.

```powershell
if (!(Test-Path .env.docker)) { Copy-Item .env.docker.example .env.docker }
$env:SECRET_KEY = py -c "import secrets; print(secrets.token_hex(32))"
(Get-Content .env.docker) -replace '^SECRET_KEY=.*$', "SECRET_KEY=$env:SECRET_KEY" | Set-Content .env.docker
docker compose --env-file .env.docker -f compose.yaml -f compose.local.yaml up --build -d
```

Open **http://127.0.0.1:5002**. Stop the service with:

```powershell
docker compose --env-file .env.docker -f compose.yaml -f compose.local.yaml down
```

The SQLite file stays in `data\shikshana.sqlite3`; stopping the container does not delete it. Do not remove that file unless you have another backup.

## Database and tests

- SQLite schema: `backend\sqlite_schema.sql`.
- Main persistent data file: `data\shikshana.sqlite3`.
- `py backend\init_db.py` is safe to rerun and does not reset accounts whose one-time password migration has already run.
- Add students from a CSV with `py backend\seed_students.py roster.csv`.
- Run tests with `py -m pytest backend\tests` from the project root, or `py -m pytest` from `backend`.

The app's exam registration rules are enforced in the SQLite repository and by table constraints/triggers. SQLite serializes writes for the registration and ID-allocation transactions.

## Security notes

Passwords are stored as hashes. The database and `DEMO_CREDENTIALS.txt` contain account information and must be kept private. Set a unique `SECRET_KEY`; set `COOKIE_SECURE=1` when serving over HTTPS. This is a coursework application, not a production-hardened service.

For Coolify deployment and database persistence instructions, see [README_COOLIFY.md](./README_COOLIFY.md).
