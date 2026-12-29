# Deploy SHIKSHANA on Vercel

This project is configured for **Vercel** as a Python/Flask serverless deployment with all synthetic demo data bundled in the repository (`data/shikshana.sqlite3` and `DEMO_CREDENTIALS.txt`).

## How it works on Vercel

- `requirements.txt` at the project root tells Vercel to install Flask and `python-dotenv`.
- `api/index.py` exposes the Flask WSGI app (`app`) for Vercel's Python runtime.
- `vercel.json` sets `"framework": "flask"` and bundles `backend/`, `data/shikshana.sqlite3`, `*.html`, `css/`, and `js/` into `api/index.py`. Vercel's Flask preset routes all paths directly to Flask without manual `rewrites` (which can otherwise overwrite `PATH_INFO` with `/api/index.py`).
- Because Vercel's deployment filesystem is read-only outside `/tmp`, when `VERCEL` is set in the environment the app automatically copies `data/shikshana.sqlite3` to `/tmp/shikshana.sqlite3` on cold start.
- `.vercelignore` excludes local `.env` files, backup SQLite files (`data/*.before_*.sqlite3`), tests, and caches from uploads.

## Deploy with the Vercel CLI

```powershell
npm i -g vercel
vercel
```

For a production deployment:

```powershell
vercel --prod
```

You can also connect the repository directly in the Vercel dashboard (Application / Framework Preset: **Flask**, root directory `./` — do **not** pick **Services**, since this is a single Flask app). No build command or required environment variables are needed.

## Optional environment variables

| Variable | Default | Notes |
| --- | --- | --- |
| `SECRET_KEY` | Built-in fixed eval key | Overriding is optional; fixed default keeps sessions valid across cold starts for this internal eval deployment. |
| `COOKIE_SECURE` | `1` on Vercel (`0` locally) | Set `0` only if testing over plain HTTP. |
| `DATABASE_PATH` | `/tmp/shikshana.sqlite3` on Vercel | Override only if pointing to a custom path. |

## Synthetic demo data & credentials

All data is synthetic for internal evaluation:

- **Database:** `data/shikshana.sqlite3` (41 users, 64 courses, 19 exams, 8 registrations, 36 timetable classes, 92 enrollments, 184 attendance records).
- **Credentials:** See [DEMO_CREDENTIALS.txt](./DEMO_CREDENTIALS.txt). Role defaults are `Student@123`, `Lecturer@123`, and `Admin@123`.

> **Note on SQLite writes on Vercel:** Writes (registrations, password changes, attendance updates, timetable edits, admin actions) work against `/tmp/shikshana.sqlite3` within a warm serverless instance. Because `/tmp` on Vercel is ephemeral and not shared across concurrent instances, changes may reset on cold starts or deployments. This is expected for an internal evaluation demo.
