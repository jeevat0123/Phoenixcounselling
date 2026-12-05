# Admin app

A private records app for the practice: clients, therapy sessions and notes. It holds highly
sensitive health data. It is separate from the public website and runs locally only for now.

| Document                           | Contents                                   |
| ---------------------------------- | ------------------------------------------ |
| [plan.md](plan.md)                 | The Phase 1 plan, security rules and steps |
| [architecture.md](architecture.md) | How the backend is put together            |

**Progress:** step 1 (backend foundation) is built. There are no accounts or client data yet.

## Setup

Needs Python 3.13 and [uv](https://docs.astral.sh/uv/). All commands run from `admin-api/`.

```bash
uv sync
cp .env.example .env && chmod 600 .env
# put a real key in ADMIN_DATA_KEYS (the file shows how to generate one)
uv run alembic upgrade head
uv run uvicorn app.main:create_app --factory --reload --no-server-header
```

The API is at <http://127.0.0.1:8000/api/health/ready>. Keep it on `127.0.0.1`; there is no login
yet.

## Checks

```bash
uv run ruff format --check . && uv run ruff check .
uv run mypy app
uv run pytest
```

## Rules

- Never commit `.env`, database files or keys.
- Never use real client data in tests, fixtures or screenshots.
- Run commands from `admin-api/`: the default database path is relative to it.
