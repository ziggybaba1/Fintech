# Sentinel API

Versioned Django REST API for wallets, transfers, and the double-entry ledger.
See the [root README](../../README.md) for architecture, API reference, and
testing philosophy.

```bash
poetry install
poetry run python manage.py migrate
poetry run python manage.py runserver 0.0.0.0:8000

poetry run pytest          # tests + coverage
poetry run ruff check .    # lint
```

- Swagger UI: <http://localhost:8000/api/docs/>
- OpenAPI schema: <http://localhost:8000/api/schema/>
- Health: <http://localhost:8000/api/health/>

The API uses SQLite automatically when `DATABASE_URL` is unset, so tests and
local development need no external services.
