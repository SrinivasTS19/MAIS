# Deploy SHIKSHANA with Coolify

This deployment runs the Flask application in the included Python/Debian
container and persists SQLite data in a Docker volume. It does not use
PostgreSQL.

## Configure Coolify

1. Push this project folder to a **private** Git repository. The local database,
   environment files and demo credential list are excluded from the Docker
   build context; do not add them to Git.
2. In Coolify, create a Docker Compose application from that repository.
   Select this folder as the base directory and `compose.yaml` as the Compose
   file.
3. Add these environment variables in Coolify:

   - `SECRET_KEY`: generate a unique random value, for example with
     `python -c "import secrets; print(secrets.token_hex(32))"`.
   - `COOKIE_SECURE=1`: keeps session cookies HTTPS-only. Keep HTTPS enabled on
     the Coolify domain.

4. Route the domain to service `app` on container port `5000`. Compose exposes
   the port to Coolify without publishing an extra host port.
5. Deploy and wait for the service health check to pass. `/api/health` reports
   whether Flask can connect to SQLite.

## Persistent database

Compose creates the named volume `shikshana_data` and mounts it at `/data`.
Redeploying the app preserves this volume. The image intentionally does **not**
contain the local SQLite database or student records.

On first start, the app creates an empty database schema. An empty database has
no users or course records, so existing accounts cannot log in until the
database is restored. Transfer `data/shikshana.sqlite3` to the server through a
private channel, then place it at `/data/shikshana.sqlite3` in the persistent
volume **before opening the app to users**. If the service has already started,
stop it before replacing the SQLite file, then start it again so the safe
startup migrations can run.

Keep database backups private. Do not put the database, WAL files, backups,
`.env` files, or `DEMO_CREDENTIALS.txt` in a public repository or image.

## Local Docker testing

Use the local Compose overlay to keep the project database in `data/` and
publish port 5002:

```powershell
if (!(Test-Path .env.docker)) { Copy-Item .env.docker.example .env.docker }
$env:SECRET_KEY = py -c "import secrets; print(secrets.token_hex(32))"
(Get-Content .env.docker) -replace '^SECRET_KEY=.*$', "SECRET_KEY=$env:SECRET_KEY" | Set-Content .env.docker
docker compose --env-file .env.docker -f compose.yaml -f compose.local.yaml up --build -d
```

Open `http://127.0.0.1:5002`. Stop the local service with:

```powershell
docker compose --env-file .env.docker -f compose.yaml -f compose.local.yaml down
```

This is a coursework application, not a production-hardened system. Coolify
provides deployment and HTTPS routing; it does not replace an application
security review, database backups, or operational monitoring.
