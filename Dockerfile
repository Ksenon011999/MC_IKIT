FROM python:3.12.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies separately to reuse the layer when application code changes.
COPY requirements requirements-container.txt ./
RUN python -m pip install -r requirements-container.txt

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home app \
    && mkdir -p /app/MCIKIT/media \
    && chown -R app:app /app

# Only code, UI assets and the API contract; no local data, credentials or reports.
COPY --chown=app:app MCIKIT/manage.py MCIKIT/manage.py
COPY --chown=app:app MCIKIT/MCIKIT/ MCIKIT/MCIKIT/
COPY --chown=app:app MCIKIT/backend/ MCIKIT/backend/
COPY --chown=app:app MCIKIT/frontend/ MCIKIT/frontend/
COPY --chown=app:app docs/api/openapi.yaml docs/api/openapi.yaml

USER app
EXPOSE 8000

# Local educational environment. Compose waits for the database before startup.
CMD ["sh", "-c", "python MCIKIT/manage.py migrate --noinput && exec python MCIKIT/manage.py runserver 0.0.0.0:8000 --noreload"]
