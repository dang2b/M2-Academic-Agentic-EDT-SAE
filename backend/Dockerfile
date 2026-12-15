FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Non-root user; uid 1000 matches the usual host user, so the dev bind mount stays writable
RUN useradd --create-home --uid 1000 app
WORKDIR /app

# requirements-dev.lock (adds the test tools) in docker-compose.yml, requirements.lock in production.
# Lock files pin every dependency with hashes: regenerate them after editing requirements*.txt (see AGENTS.md).
ARG REQUIREMENTS=requirements.lock
COPY requirements.lock requirements-dev.lock ./
RUN pip install --require-hashes --only-binary :all: -r ${REQUIREMENTS}

# Only what the API needs: no tests, no local files
COPY --chown=app:app alembic.ini config.py db.py main.py pagination.py seed.py ./
COPY --chown=app:app migrations ./migrations
COPY --chown=app:app models ./models
COPY --chown=app:app repositories ./repositories
COPY --chown=app:app routers ./routers
COPY --chown=app:app schemas ./schemas
COPY --chown=app:app scheduling ./scheduling

USER app
EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn main:app --host 0.0.0.0 --port 8000"]
