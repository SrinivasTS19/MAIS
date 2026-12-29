# Deploy SHIKSHANA with Coolify

This deployment runs the Flask application in the included Python/Debian
container and persists SQLite data in a Docker volume. It does not use
PostgreSQL.

## Configure Coolify

1. Push this project folder to a **private** Git repository. The synthetic
   evaluation database at `data/shikshana.sqlite3` must be included in the
   repository because it is the image's first-start seed. Keep access to the
   repository restricted; `.gitignore` excludes backups, `.env` files, and
   `DEMO_CREDENTIALS.txt`.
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
On first start, the container copies the bundled `data/shikshana.sqlite3` into
that volume and runs database migrations. A volume containing only an empty
schema is also initialized from the bundled sample. Any database with
application records is preserved across redeploys; the bundled seed is not
copied over it.

The database contains evaluation accounts and academic records. Keep the
repository, deployment, and database backups private. Do not add `.env` files
or `DEMO_CREDENTIALS.txt` to the image or repository.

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
