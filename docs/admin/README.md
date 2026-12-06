# Admin app

A private records app for the practice: clients, therapy sessions and notes. It holds highly
sensitive health data. It is separate from the public website and runs locally only for now.

| Document                           | Contents                                   |
| ---------------------------------- | ------------------------------------------ |
| [plan.md](plan.md)                 | The Phase 1 plan, security rules and steps |
| [architecture.md](architecture.md) | How the backend is put together            |
| [security.md](security.md)         | Encryption keys, rotation, the access log  |
| [api.md](api.md)                   | Routes, sign-in flow and command line      |
| [ui.md](ui.md)                     | The screens: running them, privacy rules   |
| [data-model.md](data-model.md)     | Tables and which columns are encrypted     |

**Progress:** steps 1 to 9 are built: the whole backend, and screens for sign-in, settings, Today,
clients, sessions and notes. Account and access log screens and the runbook come next.

## Setup

Needs Python 3.13 and [uv](https://docs.astral.sh/uv/). All commands run from `admin-api/`.

```bash
uv sync
cp .env.example .env && chmod 600 .env
uv run phoenix-admin generate-key    # paste the result into ADMIN_DATA_KEYS in .env
uv run alembic upgrade head
uv run phoenix-admin create-user --email you@example.com --name "Your Name" --role admin
uv run uvicorn app.main:create_app --factory --reload --no-server-header --no-proxy-headers --no-access-log
```

The API is at <http://127.0.0.1:8000/api/health/ready>. Keep it on `127.0.0.1`. Run
`uv run alembic upgrade head` again after pulling new steps.

The screens are part of the website: run `npm start` in the repository root and open
<http://localhost:4200/admin>. See [ui.md](ui.md).

## Checks

```bash
uv run ruff format --check . && uv run ruff check .
uv run mypy app
uv run pytest
uv run coverage report --include='app/auth/*,app/core/crypto.py,app/audit/*' --fail-under=95
```

## Rules

- Never commit `.env`, database files or keys.
- Never use real client data in tests, fixtures or screenshots.
- Run commands from `admin-api/`: the default database path is relative to it.
