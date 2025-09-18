# Repository Guidelines

## Project Structure & Module Organization
- Root: `manage.py`, `requirements*.txt`, `pytest.ini`, `.env` (local), `db.sqlite3` (dev only)
- Apps: `accounts/`, `inventory/`, `templates_app/`, `jobs/`, `audit/`
- Project config: `config/` (settings, urls, asgi, celery, middleware)
- Tests: `test/` (e.g., `test_jobs.py`, `test_permissions.py`) and per‑app `tests.py`

## Architecture Overview
- Django REST API + DRF; JWT auth, role/permission checks in `accounts`.
- Async: Channels + Redis for WebSockets; Celery + Redis for background jobs.
- Settings via `config/settings.py` and `.env`; OpenAPI via `drf-spectacular`.

## Build, Test, and Development Commands
- Create env: `python -m venv .venv && source .venv/bin/activate`
- Install deps: `pip install -r requirements-dev.txt`
- Migrate DB: `python manage.py migrate`
- Seed data: `python manage.py seed_roles && python manage.py seed_inventory`
- Run API: `python manage.py runserver 8000`
- Celery: `celery -A config worker -l info` and `celery -A config beat -l info`
- Tests: `pytest -q`

## Coding Style & Naming Conventions
- Python 3.x; 4‑space indents; UTF‑8.
- Names: functions/modules `snake_case`; classes/models `PascalCase`; constants `UPPER_SNAKE_CASE`.
- Formatting: `black .`; Imports: `isort .` (use defaults).

## Testing Guidelines
- Frameworks: `pytest`, `pytest-django` (`DJANGO_SETTINGS_MODULE=config.settings`).
- Discovery: `test/` and `test_*.py`.
- Coverage targets (if using `pytest-cov`): 85% project‑wide; 90% for `accounts` auth and `jobs` scheduling.
  Example: `pytest --cov=accounts --cov=jobs --cov-report=term-missing --cov-fail-under=85 -q`.

## Commit & Pull Request Guidelines
- Commits: imperative and scoped, e.g., `jobs: add schedule enqueue util`.
- Reference issues in body (e.g., `Refs #123`) and call out migrations.
- PRs: include summary, rationale, test plan (`pytest` output), and any API changes.

## Security & Configuration Tips
- `.env`: `SECRET_KEY`, `DEBUG`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `REDIS_URL`, `CELERY_*`.
- SQLite for dev; for Postgres install `psycopg[binary]` and configure via env.
- Production: set `DEBUG=False` and `REFRESH_COOKIE_SECURE=True`.

## Docker & Devcontainer (Optional)
- Docker quickstart:
  - `docker run -d --name redis -p 6379:6379 redis:7`
  - `docker run --rm -it -p 8000:8000 -v "$PWD":/app -w /app --env REDIS_URL=redis://host.docker.internal:6379 python:3.11 bash -lc "pip install -r requirements-dev.txt && python manage.py migrate && python manage.py runserver 0.0.0.0:8000"`
- Devcontainer tips: base `mcr.microsoft.com/devcontainers/python:3.11`; forward 8000/6379; run `pip install -r requirements-dev.txt` in `postCreateCommand`; run `python manage.py migrate` on start.

