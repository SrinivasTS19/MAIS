FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/data/shikshana.sqlite3

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

RUN groupadd --system app && useradd --system --gid app --create-home app
RUN mkdir -p /data && chown app:app /data

COPY --chown=app:app backend/ ./backend/
COPY --chown=app:app css/ ./css/
COPY --chown=app:app js/ ./js/
COPY --chown=app:app *.html ./
COPY --chown=app:app data/shikshana.sqlite3 /data/shikshana.sqlite3

USER app

EXPOSE 5000

CMD ["sh", "-c", "python backend/init_db.py && exec gunicorn --chdir backend --bind 0.0.0.0:5000 --workers 2 --threads 4 wsgi:app"]
