# Admin app: execution plan

You are building a private records app for Phoenix Psychological Services, a counselling practice
in Chennai. It holds client details, therapy sessions and session notes: highly sensitive mental
health data. Read this whole file before starting. Work through the steps in order.

## 0. Context

- The repository already holds the public website (Angular 20, `src/`), documented in `docs/`.
  Read `CLAUDE.md` and `docs/README.md` first. Do not change the public pages, except where a step
  says to update `docs/README.md`, `CLAUDE.md`, `.gitignore` or `.prettierignore`.
- Branch: `feature/admin-api` (already created from `refactor/cleanup`). Commit each finished step
  on it. **Never push.** A push to `main` deploys the public site.
- It runs locally only for now. There is no hosting decision yet.
- No real client data may be used anywhere: not in tests, fixtures, seed data or screenshots.
  Use obviously fake names.

### People and roles

| Role         | Person                     | Can                                                          |
| ------------ | -------------------------- | ------------------------------------------------------------ |
| `admin`      | Jeeva (developer, owner)   | Everything: clinical data, accounts, access log, settings    |
| `counsellor` | Uma Maheswari (counsellor) | Clients, sessions, notes, all clinical data; her own profile |

Only these accounts exist. There is no sign-up. Every view of clinical data is written to the
access log, including the admin's.

### Decisions already made

| Topic    | Decision                                                                 |
| -------- | ------------------------------------------------------------------------ |
| Backend  | Python 3.13, FastAPI, Pydantic v2                                        |
| Database | SQLite file via async SQLAlchemy 2 + `aiosqlite`; Alembic for migrations |
| Frontend | The website's Angular app, under `/admin`, with its theme (see below)    |
| Auth     | Password (Argon2id) + TOTP authenticator codes; server-side sessions     |
| Later    | Move to PostgreSQL; passkeys; AI features; hosting. Design so these fit. |

**Changed on 2026-12-06 at the owner's request:** the screens were first built as a separate
project, `admin-web/`. They now live in `src/app/features/admin/`. Where steps 7 and 8 below
say "admin-web", port 4300, "no Bootstrap" or "web manifest", [ui.md](ui.md) is what holds.
The production build leaves the area out until hosting is decided.

### Open decisions: use these defaults, do not block on them

| Decision    | Default to build                                                          |
| ----------- | ------------------------------------------------------------------------- |
| Note format | Four plain-language boxes (see step 7)                                    |
| Language    | English only; keep UI text in templates, no translation framework yet     |
| Passkeys    | Not in Phase 1; leave `auth/` structured so a passkey method can be added |

## 1. Rules for you

1. Security decisions in section 3 are requirements. If one seems impossible, stop and report;
   do not weaken it.
2. Never log, print, or put in error messages any decrypted clinical text, passwords, TOTP
   secrets, session tokens or recovery codes.
3. Never commit `.env`, database files, keys, or anything under `admin-api/data/`.
4. Only add dependencies listed in this plan. If you need another, explain why in the commit
   message and in the step's docs.
5. Before committing a step, all of that step's checks must pass (section 6). If a check fails and
   you cannot fix it, stop and report the output.
6. Keep `docs/admin/` true to the code. A step is not finished until its docs are updated.
7. Use portable SQL only: no SQLite-only or PostgreSQL-only column types, no raw SQL outside
   migrations and `core/database.py`. The database will move to PostgreSQL later.
8. If the environment blocks you (for example `uv` is missing), stop and tell the user the exact
   command they need to run. Do not install system software yourself.

### Prerequisites to check before step 1

- `python3 --version` reports 3.13.
- `uv --version` works. If not, ask the user to install it:
  `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Node 22: `source ~/.nvm/nvm.sh && nvm use 22` (installed with nvm).
- Google Chrome at `/usr/bin/google-chrome` (for frontend tests; set `CHROME_BIN`).

## 2. Repository layout to create

```
admin-api/
  pyproject.toml  uv.lock  .python-version  .env.example  alembic.ini
  app/
    main.py                 app factory, middleware, routers under /api
    cli.py                  Typer CLI: create-user, reset-mfa, disable-user
    core/
      config.py             Settings (pydantic-settings, prefix ADMIN_)
      database.py           engine, session dependency, SQLite pragmas
      models.py             DeclarativeBase, naming convention, mixins (UUID pk, timestamps)
      middleware.py         security headers, request id
      crypto.py             AES-GCM field encryption
      errors.py             error handlers; no internal details to clients
    auth/                   models, schemas, service, router, dependencies, passwords, totp
    audit/                  models, service (record()), router (admin only)
    clients/                models, schemas, service, router
    therapy/                therapy sessions and notes: models, schemas, service, router
    dashboard/              Today screen: service, router
    admin/                  user management router (admin only)
    ai/                     empty package with README: the only place AI calls will live
    health/                 router
  migrations/               Alembic (render_as_batch=True)
  tests/
  data/                     SQLite file lives here (git-ignored)
src/app/features/admin/     the screens, part of the website's Angular app
docs/admin/                 README, architecture, security, data-model, api, ui, runbook, plan
.github/workflows/admin.yaml
```

Each backend area uses the same files: `models.py` (tables), `schemas.py` (Pydantic input and
output), `service.py` (business rules **and access checks**), `router.py` (thin HTTP layer).
Access checks live in services so tests can cover them directly.

**Naming:** auth sessions are `auth_sessions`; therapy sessions are `therapy_sessions`. Never use
a bare `sessions` table or module name.

## 3. Security requirements

| Area             | Requirement                                                                                                                                                                                                                                                                                                                                               |
| ---------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Passwords        | Argon2id via `argon2-cffi`, default parameters. Minimum length 12. Rehash on login when parameters change.                                                                                                                                                                                                                                                |
| TOTP             | `pyotp`, 30 s step, accept ±1 step, reject reuse of the last accepted code. Secret stored encrypted (`core/crypto.py`). 10 one-time recovery codes, stored hashed (Argon2id), shown once.                                                                                                                                                                 |
| Login flow       | Password correct → session in state `mfa_pending` (5 min) → TOTP or recovery code → state `active`. A `mfa_pending` session can call only the MFA endpoints. Same error message for unknown email and wrong password.                                                                                                                                     |
| Trusted device   | After TOTP, the user may tick "Trust this device for 30 days": a separate random token cookie, stored hashed, that skips TOTP (never the password) on that browser. Listed and revocable in the profile.                                                                                                                                                  |
| Session tokens   | 32 random bytes (`secrets.token_urlsafe`). Store only the SHA-256 hash in `auth_sessions`. Cookie `phoenix_session`: HttpOnly, SameSite=Strict, Path=/, Secure when `ADMIN_COOKIE_SECURE=true` (default true; false only in `local`).                                                                                                                     |
| Session lifetime | Idle timeout 15 min, absolute 12 h. Every authenticated request updates `last_seen_at`. Rotate the token on login and on MFA success.                                                                                                                                                                                                                     |
| CSRF             | Double-submit: on login, set readable cookie `phoenix_csrf` (random). Every POST, PUT, PATCH, DELETE must send header `X-CSRF-Token` equal to it, compared with `hmac.compare_digest`. Reject with 403 otherwise.                                                                                                                                         |
| Rate limiting    | Store attempts in table `login_attempts`. After 5 failures for one email within 15 min, lock that email for 15 min. After 20 failures from one IP within 15 min, block that IP for 15 min. Applies to password and MFA steps.                                                                                                                             |
| Field encryption | AES-256-GCM (`cryptography`), random 12-byte nonce per value. Stored format: `v1:<key_id>:<base64(nonce+ciphertext)>`. Keys from `ADMIN_DATA_KEYS` (JSON map key_id → base64 32 bytes) and `ADMIN_ACTIVE_KEY_ID`. A SQLAlchemy `TypeDecorator` `EncryptedText` does this transparently.                                                                   |
| Encrypted fields | All note text, addenda, risk details, presenting concerns, TOTP secrets. Names, phone numbers and dates stay plain so they can be searched; the runbook says the disk must be encrypted.                                                                                                                                                                  |
| Access control   | Every service function takes the current user and checks the role. Phase 1: both roles may read and write clinical data; only `admin` may manage users, read the access log, and hard-delete. Write it as explicit permission checks (`require(user, Permission.X)`) so roles can be narrowed later.                                                      |
| Access log       | Table `audit_events`, written by `audit.service.record()`. Append-only: Alembic migration creates SQLite triggers that `RAISE(ABORT)` on UPDATE and DELETE. Record logins (success and failure), logout, MFA changes, user changes, every read of a client page or note, every create, update, sign, close, delete. Never store clinical text in the log. |
| Responses        | Security headers on every response: `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`. HSTS when environment is not `local`.                                            |
| API docs         | `/api/docs` and the OpenAPI schema only when `ADMIN_ENVIRONMENT=local`. The local `/api/docs` page alone may use a looser CSP for Swagger UI.                                                                                                                                                                                                             |
| CORS             | Off. In development the Angular dev server proxies `/api` to the API, so both are one origin.                                                                                                                                                                                                                                                             |
| Errors           | Generic JSON errors (`{"detail": "..."}`); full details only in server logs, without sensitive values. 404 (not 403) for records the user may not see.                                                                                                                                                                                                    |
| Database file    | `admin-api/data/phoenix-admin.db`, created with mode 0600. Pragmas on every connection: `foreign_keys=ON`, `journal_mode=WAL`, `busy_timeout=5000`, `synchronous=NORMAL`.                                                                                                                                                                                 |

## 4. Data model (Phase 1)

All tables: `id` UUID primary key (SQLAlchemy `Uuid`), `created_at`, `updated_at` (UTC, stored via
a `UTCDateTime` TypeDecorator that rejects naive datetimes). Use `created_by_id` where useful.

**users**: email (unique, lower-cased), full_name, role (`admin` | `counsellor`), password_hash,
totp_secret (encrypted, nullable until set up), totp_last_step, mfa_enabled_at, is_active,
last_login_at.

**recovery_codes**: user_id, code_hash, used_at.

**auth_sessions**: user_id, token_hash (unique), state (`mfa_pending` | `active`), created_at,
last_seen_at, expires_at, ip, user_agent, revoked_at.

**trusted_devices**: user_id, token_hash, label (from user agent), created_at, last_used_at,
expires_at, revoked_at.

**login_attempts**: email, ip, step (`password` | `mfa`), succeeded, at.

**clients**: code (human id, `PC-0001`, unique, sequential), full_name, preferred_name, phone,
email, date_of_birth (nullable), gender (free text, nullable), guardian_name, guardian_phone,
emergency_name, emergency_phone, emergency_relation, referral_source, presenting_concerns
(encrypted), status (`enquiry` | `active` | `paused` | `closed`), closed_at, closed_reason,
risk_flag (bool), risk_details (encrypted), tags (JSON list of strings), ai_consent (bool),
ai_consent_at, ai_consent_scope (text), created_by_id. Only `full_name` and `phone` are required.

**therapy_sessions**: client_id, starts_at, duration_minutes (default 50), mode (`in_person` |
`online` | `phone`), attendance (`scheduled` | `attended` | `cancelled` | `no_show`), session_number
(per client, assigned on create), external_ref (nullable; for Calendly later).

**session_notes** (one per therapy session): therapy_session_id (unique), client_shared,
observations, interventions, plan_homework (all encrypted), risk_concern (bool), status (`draft` |
`signed`), version (integer, for optimistic locking), signed_at, signed_by_id, ai_generated (bool,
default false). A signed note can never change; the service rejects it and a SQLite trigger
enforces it.

**note_addenda**: session_note_id, body (encrypted), created_by_id, created_at. Insert only.

**audit_events**: at, user_id (nullable for failed logins), action (string enum), entity_type,
entity_id, client_id (nullable), ip, user_agent, detail (JSON; never clinical text).

## 5. API (Phase 1)

All under `/api`. JSON in and out. All endpoints except health and login need an `active`
session. List endpoints use `?page=` and `?page_size=` (max 100) and return `{items, total}`.

| Method     | Path                                  | Who     | Purpose                                                                 |
| ---------- | ------------------------------------- | ------- | ----------------------------------------------------------------------- |
| GET        | `/health/live`, `/health/ready`       | all     | Liveness; readiness checks the database                                 |
| POST       | `/auth/login`                         | all     | Email + password → `{mfa_required}`                                     |
| POST       | `/auth/mfa/verify`                    | pending | TOTP or recovery code, optional `trust_device`                          |
| POST       | `/auth/logout`                        | user    | Revoke session                                                          |
| GET        | `/auth/me`                            | user    | Current user, role, MFA state, idle seconds left                        |
| POST       | `/auth/mfa/setup`                     | user    | Start setup: returns `otpauth://` URI                                   |
| POST       | `/auth/mfa/confirm`                   | user    | Confirm first code; returns recovery codes once                         |
| GET/DELETE | `/auth/devices`, `/auth/devices/{id}` | user    | List and revoke trusted devices                                         |
| POST       | `/auth/password`                      | user    | Change password (needs current password)                                |
| GET        | `/dashboard/today`                    | user    | Next session, today's sessions, drafts, flagged, follow-ups             |
| GET        | `/clients`                            | user    | List; `q` (name, phone, code), `status`, `flagged`                      |
| POST       | `/clients`                            | user    | Create (name + phone required)                                          |
| GET        | `/clients/{id}`                       | user    | Detail (logged as a read)                                               |
| PATCH      | `/clients/{id}`                       | user    | Update                                                                  |
| POST       | `/clients/{id}/close`, `/reopen`      | user    | Close with reason; reopen                                               |
| DELETE     | `/clients/{id}`                       | admin   | Hard delete (cascades; logged)                                          |
| GET        | `/clients/{id}/sessions`              | user    | Sessions, newest first                                                  |
| POST       | `/clients/{id}/sessions`              | user    | Create session (also creates an empty draft note)                       |
| GET/PATCH  | `/sessions/{id}`                      | user    | Read or update session details                                          |
| GET        | `/sessions/{id}/note`                 | user    | Note with addenda (logged as a read)                                    |
| PUT        | `/sessions/{id}/note`                 | user    | Autosave draft; body includes `version`; 409 on mismatch; 409 if signed |
| POST       | `/sessions/{id}/note/sign`            | user    | Sign and lock                                                           |
| POST       | `/sessions/{id}/note/addenda`         | user    | Add addendum to a signed note                                           |
| GET        | `/search`                             | user    | Clients by name, phone, code                                            |
| GET/POST   | `/admin/users`                        | admin   | List, create (returns a one-time temporary password)                    |
| PATCH      | `/admin/users/{id}`                   | admin   | Disable, enable, change role, reset MFA                                 |
| GET        | `/admin/audit`                        | admin   | Filter by user, client, action, date                                    |

CLI (`uv run phoenix-admin ...`): `create-user --email --name --role` (prompts for password),
`reset-mfa --email`, `disable-user --email`. The first admin is created with the CLI.

## 6. Checks

Backend, from `admin-api/`:

```bash
uv run ruff format --check . && uv run ruff check .
uv run mypy app          # strict
uv run pytest            # coverage: fail under 85% overall, 95% for app/auth, app/core/crypto.py, app/audit
uv run alembic upgrade head && uv run alembic downgrade base && uv run alembic upgrade head   # on a temp DB
```

Frontend, from the root: `npm run format:check`, `npm run lint`, `npm run test:ci`,
`npm run build`, and `npx ng build --configuration development` (which includes `/admin`).

Keep `.prettierignore` up to date for `admin-api/`.

## 7. Steps

Each step ends with: checks pass → docs updated → commit `admin: <step summary>`.

### Step 1: backend foundation

- `pyproject.toml` (uv). Dependencies: `fastapi`, `uvicorn[standard]`, `pydantic-settings`,
  `sqlalchemy[asyncio]`, `aiosqlite`, `alembic`. Dev: `pytest`, `pytest-cov`, `httpx`, `ruff`,
  `mypy`, `anyio`.
- `core/config.py`: `ADMIN_ENVIRONMENT` (`local` | `production`), `ADMIN_DATABASE_URL` (default
  `sqlite+aiosqlite:///./data/phoenix-admin.db`), `ADMIN_COOKIE_SECURE`, `ADMIN_DATA_KEYS`,
  `ADMIN_ACTIVE_KEY_ID`, `ADMIN_SESSION_IDLE_MINUTES` (15), `ADMIN_SESSION_MAX_HOURS` (12). Required
  keys missing → start-up fails with a clear message (no secrets in it).
- `core/database.py` with the pragmas from section 3; `core/models.py` with naming convention,
  `UTCDateTime`, UUID and timestamp mixins; `core/middleware.py` headers; `core/errors.py`.
- Health router. Alembic with `render_as_batch=True`, async env, empty initial revision.
- `.env.example` (no real keys; include a command to generate one). Root `.gitignore`: add
  `admin-api/.env`, `admin-api/data/`, `admin-api/.venv/`, `__pycache__/`, `.coverage`.
  Root `.prettierignore`: add `admin-api/.venv`, `admin-api/data`, `admin-web/dist`,
  `admin-web/.angular`.
- Tests: health endpoints, readiness 503 when DB unreachable, headers on every response, docs
  hidden outside `local`, start-up fails without required settings, pragmas applied.
- Docs: `docs/admin/README.md` (setup, commands), `docs/admin/architecture.md`. Link
  `docs/admin/README.md` from `docs/README.md`; add an "Admin app" line to `CLAUDE.md`.

### Step 2: encryption and access log

- `core/crypto.py`: `encrypt`, `decrypt`, `EncryptedText` TypeDecorator, key rotation support
  (decrypt with any known key, encrypt with active key), `generate-key` CLI command.
- `audit/`: model, migration with append-only triggers, `record()` taking user, action, entity,
  client, request info.
- Tests: round trip, tamper detection (modified ciphertext fails), unknown key id fails, rotation,
  no plaintext in the stored value, audit UPDATE and DELETE raise.
- Docs: `docs/admin/security.md` (keys: generation, storage, rotation, what is encrypted and why).

### Step 3: users and authentication

- Add `argon2-cffi`, `pyotp`, `typer`.
- Tables: users, recovery_codes, auth_sessions, trusted_devices, login_attempts.
- Endpoints `/auth/*` and the CLI. Dependencies: `current_session`, `current_user`,
  `require(Permission.X)`, CSRF check for unsafe methods.
- Tests (aim for every rule in section 3): wrong password and unknown email give identical
  responses and timing within reason; lockout after 5; IP block after 20; pending session cannot
  reach clinical endpoints; TOTP replay rejected; recovery code works once; trusted device skips
  TOTP but not password; idle and absolute expiry; token rotation; logout revokes; CSRF missing or
  wrong → 403; cookies have the right flags; disabled user cannot log in and their sessions end;
  every login, failure and logout is audited.
- Docs: security.md (auth flow diagram in text), `docs/admin/api.md` (auth section).

### Step 4: clients

- Tables and endpoints for clients; `code` assigned sequentially in a transaction.
- Permissions: both roles CRUD; hard delete admin only.
- Tests: create with only name and phone; validation (phone format: digits, spaces, `+`);
  search by name, phone, code; filters; close and reopen; delete as counsellor → 403, as admin →
  gone with cascade; reads and writes audited; encrypted fields not plain in the DB file.
- Docs: `docs/admin/data-model.md`, api.md.

### Step 5: therapy sessions and notes

- Tables and endpoints; creating a session creates an empty draft note and the next
  `session_number`.
- Notes: autosave with `version` (409 on mismatch), sign locks (service check + trigger), addenda
  only on signed notes, `risk_concern=true` on sign sets the client's `risk_flag`.
- Tests: version conflict, editing signed note rejected by service and by trigger, addendum on
  draft rejected, risk flag propagation, note reads audited, all note text encrypted at rest.
- Docs: data-model.md, api.md.

### Step 6: dashboard, search, admin endpoints

- `/dashboard/today` (timezone Asia/Kolkata for "today"), `/search`, `/admin/users`, `/admin/audit`.
- Tests: dashboard buckets, admin-only endpoints refuse counsellor, temporary password flow
  forces password change at next login.
- Docs: api.md complete for Phase 1.

### Step 7: admin-web foundation

- `admin-web/`: Angular 20, standalone components, OnPush, signals, `@angular/cdk` for dialogs,
  overlays and a11y. No Bootstrap. Prettier, ESLint (angular-eslint, template a11y), Karma tests,
  same conventions as the public site (`docs/development.md`).
- Dev server on port 4300 with `proxy.conf.json` sending `/api` to `http://localhost:8000`.
- Design tokens copied from `src/styles/_colors.css` (cream page, orange primary, sage), base text
  16 px, tap targets ≥ 44 px, mobile-first CSS: bottom tab bar under 992 px, left sidebar above.
- Core pieces: `ApiService` (fetch with credentials), HTTP interceptor (CSRF header from cookie,
  401 → login, 409 surfaced to caller), `AuthStore` (signals), route guards (logged in, admin),
  idle timer (warning at 13 min, sign out at 15), toast and undo service.
- Privacy: a "Privacy mode" toggle in More that blurs client names; blur the page when the tab is
  hidden (`visibilitychange`). No service worker, no localStorage or IndexedDB for any client
  data. A web manifest so the app can be added to the home screen.
- Screens: Sign in, MFA code, first-time MFA setup (QR from the `otpauth://` URI; add `qrcode`
  npm package), show recovery codes once, More (profile, password, devices, privacy mode, sign out).
- Tests: interceptor, guards, idle timer, login flow components.
- Docs: `docs/admin/ui.md` (layout rules, screen list).

### Step 8: clients and today screens

- **Today**: greeting, "Next" card (time, client, session number, mode, Open), today's sessions,
  "Needs attention" (drafts to finish, flagged clients, follow-ups).
- **Clients**: search box, filter chips (Active, Paused, Closed, Flagged), rows with name, last
  and next session, ⚠️ when flagged. Laptop: list left, client right.
- **New client**: name and phone required; "Add more details" expands the rest.
- **Client page**: header (name, status, session count, ⚠️), actions Call (`tel:`), WhatsApp
  (`https://wa.me/`), New note; tabs Overview, Sessions, Notes, Details. Close file with reason;
  undo toast.
- Plain words in the UI: "Close file", "Reopen", "What the client shared", never "archive" or SOAP
  terms.
- Tests: component tests for list filtering, form validation, close and undo.

### Step 9: session and note screens

- The ＋ button (bottom bar centre on phone, top bar on laptop): New client, New session, Quick
  note (pick client → today's session created → note).
- **Note screen**: header (client, date, duration, attendance, mode); four boxes: "What the client
  shared", "What I observed", "What we did", "Plan & homework"; "Risk concern this session"
  checkbox; status line "Saved · 11:52"; Sign note button with a confirm that says it cannot be
  changed afterwards. Autosave 2 s after typing stops and on blur; on 409 show "This note changed
  elsewhere" with reload. Signed notes are read-only with "Add addendum".
- Text areas grow with content and work with phone dictation.
- Tests: autosave debounce, conflict handling, signed read-only state.

### Step 10: admin screens, end-to-end check, documentation

- Admin-only in More: Accounts (list, create, disable, reset MFA), Access log (filters, newest
  first).
- Manual end-to-end run on a fresh database at 390 px and 1366 px: create admin via CLI, set up
  MFA, create counsellor, sign in as counsellor, create client, session, write note, sign, add
  addendum, close client, check the access log shows every step.
- `docs/admin/runbook.md`: start everything locally, create users, back up the SQLite file safely
  (SQLite online backup, `sqlite3 data/phoenix-admin.db ".backup backup.db"`), restore, rotate
  keys, what to do if a laptop is lost.
- `.github/workflows/admin.yaml`: on pull requests touching `admin-api/**` or
  `src/app/features/admin/**`, run the checks from section 6. No deployment.
- Report to the user: what was built, check results, anything skipped, open questions.

## 8. After Phase 1 (do not build now)

| Phase | Content                                                                                                                               |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------- |
| 2     | Intake, risk assessment and safety plan, treatment plan and goals, PHQ-9 and GAD-7 with charts, consents, documents (encrypted files) |
| 3     | Calendly webhook sync, calendar screen, reminders, payments and receipts, background jobs (Redis + `arq`)                             |
| 4     | EAP organisations and count-only reports, client record export, retention and deletion                                                |
| 5     | AI: note drafts from bullet points via `app/ai/` (consent check, removal of personal details, AI log, Uma signs)                      |
| 6     | Passkeys, PostgreSQL migration, hosting with HTTPS                                                                                    |

Phase 1 must already include: the `ai_consent` fields, `ai_generated` on notes, the empty `ai/`
package, `external_ref` on therapy sessions, and portable SQL. These make later phases additive.
