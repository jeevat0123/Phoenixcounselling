# Admin backend architecture

The screens that use this API are in the website, under `/admin`: see [ui.md](ui.md).

FastAPI, async SQLAlchemy 2, SQLite (`aiosqlite`), Alembic. All routes are under `/api`.

```
admin-api/
  app/
    main.py            create_app(): settings, keys, database, middleware, routers
    cli.py             command line: uv run phoenix-admin
    core/
      config.py        ADMIN_* settings, validated at start-up
      database.py      engine, SQLite pragmas, private database file, get_session()
      models.py        Base, naming convention, UUID and timestamp mixins, UTCDateTime
      middleware.py    security headers, request id, generic 500 responses
      errors.py        validation errors that do not echo input
      crypto.py        field encryption and the EncryptedText column type
      clock.py         the current time, replaceable in tests
    audit/             the append-only access log and record()
    auth/              accounts, sign-in, sessions, trusted devices, permissions (security.md)
    clients/           client files: search, create, update, close, delete
    therapy/           therapy sessions, session notes and addenda
    dashboard/         the Today screen data and search
    admin/             account management (the access log route is in audit/)
    health/router.py   /api/health/live and /api/health/ready
    ai/                empty: the only place future AI calls may live
  migrations/          Alembic, batch mode
  tests/
  data/                the SQLite file (git-ignored)
```

Later areas each have `models.py`, `schemas.py`, `service.py` (business rules and access checks)
and `router.py` (thin HTTP layer).

## Settings

| Variable                     | Default                                       | Notes                                   |
| ---------------------------- | --------------------------------------------- | --------------------------------------- |
| `ADMIN_ENVIRONMENT`          | `production`                                  | `local` enables API docs and drops HSTS |
| `ADMIN_DATABASE_URL`         | `sqlite+aiosqlite:///./data/phoenix-admin.db` |                                         |
| `ADMIN_COOKIE_SECURE`        | `true`                                        | may be `false` only when `local`        |
| `ADMIN_DATA_KEYS`            | required                                      | JSON of key id to base64 32-byte key    |
| `ADMIN_ACTIVE_KEY_ID`        | required                                      | must name a key above                   |
| `ADMIN_SESSION_IDLE_MINUTES` | `15`                                          | idle sign-out                           |
| `ADMIN_SESSION_MAX_HOURS`    | `12`                                          | longest sign-in                         |

How keys are used and rotated: [security.md](security.md). The keyring is process-wide, set by
`create_app()`, because column types cannot reach the application.

The project is installed as a package (`uv_build`) so that `uv run phoenix-admin` works.

## Safety behaviour

- Every response carries the security headers in `core/middleware.py`; HSTS outside `local`.
- Unexpected errors return `{"detail": "Something went wrong."}`. The log records the error type,
  request id and traceback, but not the exception message, which could contain submitted values.
- Validation errors list the field and error type, never the submitted value.
- SQL parameters are hidden from database errors (`hide_parameters`).
- `/api/health/ready` returns 503 without details if the database cannot be reached.

## Database

- Pragmas on every connection: foreign keys on, WAL, 5 s busy timeout, `synchronous=NORMAL`.
- The database file is created with mode `0600`.
- Times are stored in UTC through `UTCDateTime`, which rejects times without a timezone.
- Migrations connect **without** the foreign-key pragma, because rebuilding a table in SQLite
  batch mode would otherwise cascade-delete related rows.
- Use portable column types only; a move to PostgreSQL is planned.
- Each new `models.py` must be imported in `migrations/env.py`; a test checks that models and
  migrations match.

## API docs page

In `local`, `/api/docs` shows Swagger UI. That one page gets a looser Content Security Policy
(`DOCS_CSP` in `core/middleware.py`) allowing the inline start-up script and files from
`cdn.jsdelivr.net`, so it needs internet access. The CDN script runs on the API's own origin: once
login exists, do not use the page while signed in to a database holding real records. Outside
`local` the page does not exist and every response keeps the strict policy.
