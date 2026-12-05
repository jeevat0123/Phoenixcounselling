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
