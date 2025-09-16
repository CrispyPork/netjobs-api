# Repository Guidelines

## Project Structure & Module Organization
- Root: `manage.py`, `requirements*.txt`, `pytest.ini`, `db.sqlite3` (dev only)
- Core apps: `accounts/`, `inventory/`, `templates_app/`, `jobs/`, `audit/`
- Project config: `config/` (settings, urls, asgi, celery, middleware)
- Tests: `test/` for API and permissions tests per app

## Build, Test, and Development Commands
- Create env: `python -m venv .venv && source .venv/bin/activate`
- Install deps: `pip install -r requirements-dev.txt` (or `requirements.txt` for minimal)
- Migrate DB: `python manage.py migrate`
- Seed data: `python manage.py seed_roles && python manage.py seed_inventory`
- Run API (dev): `python manage.py runserver 8000`
- Celery worker: `celery -A config worker -l info` (and `celery -A config beat -l info`)
- Run tests: `pytest -q`

## Coding Style & Naming Conventions
- Python 3.x, 4‑space indents, UTF‑8.
- Names: modules/functions `snake_case`; classes/models `PascalCase`; settings/constants `UPPER_SNAKE_CASE`.
- Formatting: `black .`; Imports: `isort .` (use default profiles).
- Django apps live at repo root (one folder per app) with `models.py`, `views.py`, `serializers.py`, `admin.py`, `tests.py`.

## Testing Guidelines
- Framework: `pytest`, `pytest-django` with `DJANGO_SETTINGS_MODULE=config.settings`.
- Test discovery: `test/` and `test_*.py` files; prefer one test module per feature (e.g., `test_jobs.py`).
- Write API tests with DRF `APIClient`; include permission and error paths.
- Aim for meaningful coverage on serializers, views, and Celery tasks.

## Commit & Pull Request Guidelines
- Commits: imperative mood and scoped, e.g., `jobs: add schedule enqueue util`.
- Reference issues in body (e.g., `Refs #123`) and note migrations when present.
- PRs: include summary, rationale, test plan (`pytest` output), and API changes; screenshots not required for backend.

## Security & Configuration Tips
- Config via `.env` (read in `config/settings.py`): `SECRET_KEY`, `DEBUG`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `REDIS_URL`, `CELERY_*`.
- Default DB is SQLite; for Postgres install `psycopg[binary]` and set `DATABASE_URL` via `django-environ` if added.
- Local dev only: leave `DEBUG=True`; set `REFRESH_COOKIE_SECURE=True` in production.

## Agent‑Specific Notes
- Keep changes scoped; follow app boundaries and existing patterns.
- Run `pytest -q` and format (`black`, `isort`) before submitting changes.
