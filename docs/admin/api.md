# Admin API

All routes are under `/api` and use JSON. In `local`, <http://127.0.0.1:8000/api/docs> lists them.

## Rules for every route

- Everything needs an `active` session except `/health/*` and `/auth/login`. A test fails if a new
  route can be reached without one.
- Every `POST`, `PUT`, `PATCH` and `DELETE` except `/auth/login` must send the header
  `X-CSRF-Token` with the value of the `phoenix_csrf` cookie. Read the cookie before each request:
  it changes whenever the session does.
- Errors are `{"detail": "..."}`. Validation errors add `errors: [{field, type}]`.
- Unknown fields in a request body are rejected.

| Status | Meaning                                                 |
| ------ | ------------------------------------------------------- |
| `400`  | The request cannot be done, for example a weak password |
| `401`  | Not signed in, session ended, or wrong password or code |
| `403`  | Missing or wrong CSRF token, or no permission           |
| `404`  | No such record, or not yours to see                     |
| `409`  | Not possible in the current state                       |
| `422`  | The body is not valid                                   |
| `429`  | Too many failed attempts                                |

## Authentication

| Method and path             | Session | Body                               | Returns                              |
| --------------------------- | ------- | ---------------------------------- | ------------------------------------ |
| `POST /auth/login`          | none    | `email`, `password`                | `{mfa_required, mfa_setup_required}` |
| `POST /auth/mfa/setup`      | pending |                                    | `{otpauth_uri}`                      |
| `POST /auth/mfa/confirm`    | pending | `code`                             | `{recovery_codes}`, shown only once  |
| `POST /auth/mfa/verify`     | pending | `code`, optional `trust_device`    | `204`                                |
| `GET /auth/me`              | active  |                                    | see below                            |
| `POST /auth/logout`         | active  |                                    | `204`                                |
| `GET /auth/devices`         | active  |                                    | `{items, total}` of trusted devices  |
| `DELETE /auth/devices/{id}` | active  |                                    | `204`                                |
| `POST /auth/password`       | active  | `current_password`, `new_password` | `204`                                |

`/auth/me` returns `id`, `email`, `full_name`, `role`, `mfa_enabled`, `must_change_password`,
`recovery_codes_left` and `idle_seconds_left`. Calling it counts as activity. A new password must
differ from the current one.

`code` in `/auth/mfa/verify` is either the six digits from the authenticator app or a recovery code.

After login, follow the two flags:

| `mfa_required` | `mfa_setup_required` | Next                                         |
| -------------- | -------------------- | -------------------------------------------- |
| `true`         | `true`               | `/auth/mfa/setup`, then `/auth/mfa/confirm`  |
| `true`         | `false`              | `/auth/mfa/verify`                           |
| `false`        | `false`              | Signed in (this browser is a trusted device) |

Setup and confirm return `409` once an authenticator exists. To replace it, run
`uv run phoenix-admin reset-mfa --email ...`.

## Command line

From `admin-api/`:

```bash
uv run phoenix-admin create-user --email you@example.com --name "Your Name" --role admin
uv run phoenix-admin reset-mfa --email you@example.com
uv run phoenix-admin reset-password --email you@example.com   # forgotten password
uv run phoenix-admin disable-user --email you@example.com
uv run phoenix-admin generate-key
uv run phoenix-admin backup --to /path/new-file.db            # see runbook.md
```

Roles are `admin` and `counsellor`. `create-user` and `reset-password` ask for the password (12 to
128 characters). `reset-password` keeps the authenticator and signs the account out everywhere; add
`--temporary` when setting it for someone else, so that they must choose their own.

## Clients

Both roles can do everything here except delete.

| Method and path             | Does                                  | Returns           |
| --------------------------- | ------------------------------------- | ----------------- |
| `GET /clients`              | List and search                       | `{items, total}`  |
| `POST /clients`             | Create                                | `201`, the client |
| `GET /clients/{id}`         | Open a file                           | the client        |
| `PATCH /clients/{id}`       | Change only the fields sent           | the client        |
| `POST /clients/{id}/close`  | Close the file; body `{reason}`       | the client        |
| `POST /clients/{id}/reopen` | Reopen; the status becomes `active`   | the client        |
| `DELETE /clients/{id}`      | Admin only. Removes the file for good | `204`             |

**List parameters:** `q`, `status`, `flagged`, `page` (from 1), `page_size` (25, at most 100).
`q` matches part of the name, preferred name or code in any case, and part of the phone number
ignoring spaces. Results are in name order. A list row has `id`, `code`, `full_name`,
`preferred_name`, `phone`, `status`, `risk_flag`, `tags`, `last_session_at` (last attended) and
`next_session_at` (next scheduled), and no clinical text.

**Fields:** see [data-model.md](data-model.md). `full_name` and `phone` are required. Phone numbers
hold digits, spaces and a leading `+`. Empty strings are saved as empty. In `PATCH`, send `null`
to clear an optional field. `status` may be `enquiry`, `active` (the default) or `paused`; only
`/close` closes a file, and a closed file must be reopened before its status changes.

**Access log:** opening, creating, changing, closing, reopening and deleting are recorded. Changes
record which fields changed, never their values. Listing and searching are not recorded.

## Sessions and notes

Both roles can do everything here. Creating a session also creates its empty draft note.

| Method and path                    | Does                                     | Returns                 |
| ---------------------------------- | ---------------------------------------- | ----------------------- |
| `GET /clients/{id}/sessions`       | List, newest first (`page`, `page_size`) | `{items, total}`        |
| `POST /clients/{id}/sessions`      | Create; not on a closed file             | `201`, the session      |
| `GET /sessions/{id}`               | Session details                          | the session             |
| `PATCH /sessions/{id}`             | Change only the fields sent              | the session             |
| `GET /sessions/{id}/note`          | Open the note                            | the note with `addenda` |
| `PUT /sessions/{id}/note`          | Save the draft                           | the note                |
| `POST /sessions/{id}/note/sign`    | Sign and lock; body `{version}`          | the note                |
| `POST /sessions/{id}/note/addenda` | Add to a signed note; body `{body}`      | `201`, the addendum     |

**Session fields:** `starts_at` (required, with a timezone; returned in UTC), `duration_minutes`
(1 to 600, default 50), `mode` (`in_person` default, `online`, `phone`), `attendance`
(`scheduled` default, `attended`, `cancelled`, `no_show`). `session_number` counts per client.
Each session also reports `note_status`: `draft` or `signed`.

**Saving a note:** send every field: `version`, `client_shared`, `observations`, `interventions`,
`plan_homework` (text up to 20,000 characters, or `null`) and `risk_concern`. `version` is the one
the edit started from; the reply has the new one. `409` means the note was saved elsewhere or is
already signed, and nothing was written.

**Signing** needs the current `version`, so nobody signs text they have not seen. It cannot be
undone. A note signed with `risk_concern` also sets the client's `risk_flag`; signing without it
never clears a flag. The save and sign replies leave `addenda` empty.

**Access log:** creating and changing sessions, and opening, saving, signing and adding to notes,
are recorded. Session lists and details hold no note text and are not recorded.

## Today and search

Names and times only, never note text. These views are not recorded in the access log.

| Method and path        | Returns                                                                      |
| ---------------------- | ---------------------------------------------------------------------------- |
| `GET /dashboard/today` | `date`, `next`, `today`, `drafts`, `flagged`, `follow_ups`                   |
| `GET /search?q=`       | `{items, total}` of client list rows, closed files included (`page_size` 10) |

"Today" is the date in India (`Asia/Kolkata`).

| Part         | Contents                                                                                  |
| ------------ | ----------------------------------------------------------------------------------------- |
| `next`       | The scheduled session running now or coming soonest, else `null`                          |
| `today`      | All of today's sessions in time order, whatever their attendance                          |
| `drafts`     | Unsigned notes of sessions that have begun and were not cancelled or missed, oldest first |
| `flagged`    | Clients with a risk flag whose file is not closed                                         |
| `follow_ups` | Active clients with no scheduled session from today on; longest unseen first              |

`drafts`, `flagged` and `follow_ups` are `{items, total}` with at most 20 items. A session item has
`session_id`, `client_id`, `client_code`, `client_name`, `risk_flag`, `session_number`,
`starts_at`, `duration_minutes`, `mode`, `attendance` and `note_status`. A follow-up has `client`
and `last_session_at` (the last attended session, or `null`).

## Admin

Only the `admin` role; others get `403`.

| Method and path           | Does                                     | Returns                             |
| ------------------------- | ---------------------------------------- | ----------------------------------- |
| `GET /admin/users`        | List accounts                            | `{items, total}`                    |
| `POST /admin/users`       | Create from `email`, `full_name`, `role` | `201`, `{user, temporary_password}` |
| `PATCH /admin/users/{id}` | Any of `is_active`, `role`, `reset_mfa`  | the user                            |
| `GET /admin/audit`        | The access log, newest first             | `{items, total}`                    |

**Temporary passwords** are shown once. The new user signs in with it, sets up an authenticator and
must then change the password: until then `/auth/me` reports `must_change_password`, and everything
except `/auth/password` and `/auth/logout` answers `403`.

You cannot change your own account here, so that the only admin cannot lock everyone out. The
command line can.

**Access log parameters:** `user_id`, `client_id`, `action`, `date_from`, `date_to` (whole days in
India, both included), `page`, `page_size` (50, at most 100). Each entry has the time, action, user
and name, entity, client with code and name (empty once deleted), address, browser and `detail`.
