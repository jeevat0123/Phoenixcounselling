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

`/auth/me` returns `id`, `email`, `full_name`, `role`, `mfa_enabled`, `recovery_codes_left` and
`idle_seconds_left`. Calling it counts as activity.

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
uv run phoenix-admin disable-user --email you@example.com
uv run phoenix-admin generate-key
```

Roles are `admin` and `counsellor`. `create-user` asks for the password (12 to 128 characters).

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
`preferred_name`, `phone`, `status`, `risk_flag` and `tags`, and no clinical text.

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
