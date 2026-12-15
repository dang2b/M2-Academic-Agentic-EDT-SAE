FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Non-root user; uid 1000 matches the usual host user, so the dev bind mount stays writable (code in the image stays root-owned)
RUN useradd --create-home --uid 1000 app
WORKDIR /app

# requirements-dev.lock (adds the test tools) in docker-compose.yml, requirements.lock in production.
# Lock files pin every dependency with hashes: regenerate them after editing requirements*.txt (see AGENTS.md).
ARG REQUIREMENTS=requirements.lock
COPY requirements.lock requirements-dev.lock ./
RUN pip install --require-hashes --only-binary :all: -r ${REQUIREMENTS}

# Only what the API needs: no tests, no local files. Owned by root: the app user can read but not modify the code
COPY alembic.ini config.py db.py main.py pagination.py seed.py ./
COPY migrations ./migrations
COPY models ./models
COPY repositories ./repositories
COPY routers ./routers
COPY schemas ./schemas
COPY scheduling ./scheduling

USER app
EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn main:app --host 0.0.0.0 --port 8000"]
