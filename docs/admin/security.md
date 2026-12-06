# Admin security

The requirements are in [plan.md](plan.md), section 3. This page describes what is built so far:
sign-in, field encryption and the access log.

## Signing in

```
email + password ──wrong──▶ 401, same answer for unknown email, wrong password, disabled account
      │ right
      ├── trusted device cookie for this account ──────────────▶ active session
      ▼
mfa_pending session (5 minutes, MFA routes only)
      ├── no authenticator yet: setup ▶ confirm ▶ 10 recovery codes ▶ active session
      └── authenticator: 6-digit code or recovery code ─────────▶ active session

active session ends after 15 idle minutes, 12 hours in all, logout, password change,
reset-password, reset-mfa or disable-user
```

| Item            | How                                                                              |
| --------------- | -------------------------------------------------------------------------------- |
| Passwords       | Argon2id, library defaults, 12 to 128 characters, rehashed when defaults change  |
| TOTP            | 30 s steps, one step of drift, a code and any older one cannot be used again     |
| Recovery codes  | 10, single use, stored as Argon2id hashes                                        |
| Session token   | 32 random bytes; only its SHA-256 hash is stored; new token at each stage        |
| Trusted device  | 30 days, optional, skips the code but never the password; listed and revocable   |
| Cookies         | `SameSite=Strict`, `Path=/`, `Secure`; session and device cookies are `HttpOnly` |
| CSRF            | The `X-CSRF-Token` header must equal the `phoenix_csrf` cookie                   |
| Password change | Ends all other sessions and forgets all trusted devices                          |

### Lockouts

Five failures for one email, or twenty from one address, within 15 minutes lock it for 15 minutes.
Password and code failures count together, and a correct password does not reset the count.
Attempts refused during a lock are not counted. An attempt is saved before the secret is checked,
so parallel guesses cannot slip past.

### Permissions

`app/auth/permissions.py` lists them. Both roles have clinical read and write. Only `admin` may
manage users, read the access log and hard delete. Routes depend on `current_user` or
`requires(...)`; services call `require(user, Permission.X)` as well.

## Encryption keys

Clinical text is encrypted before it reaches the database (`app/core/crypto.py`).

**Generate** a key, from `admin-api/`:

```bash
uv run phoenix-admin generate-key
```

**Store** it in `.env` (mode `0600`, never committed):

```bash
ADMIN_DATA_KEYS={"k1":"<key>"}
ADMIN_ACTIVE_KEY_ID=k1
```

**Back it up** in a password manager, kept apart from database backups. Without the key the
encrypted text cannot be recovered; with both, anyone can read it.

**Rotate** by adding a second key, making it active and restarting:

```bash
ADMIN_DATA_KEYS={"k1":"<old>","k2":"<new>"}
ADMIN_ACTIVE_KEY_ID=k2
```

New and rewritten values use `k2`. Nothing re-encrypts old values yet, so **keep every old key**.
Removing one makes the values written with it unreadable.

## What is encrypted

| Encrypted (from the step that adds the table) | Plain, so that it can be searched or sorted |
| --------------------------------------------- | ------------------------------------------- |
| All note text and addenda                     | Names                                       |
| Risk details and presenting concerns          | Phone numbers                               |
| Reasons for closing a file                    |                                             |
| TOTP secrets                                  | Dates                                       |

Because some personal details are plain, the disk holding the database must be encrypted.

Format: AES-256-GCM with a random 12-byte nonce per value, stored as
`v1:<key_id>:<base64(nonce+ciphertext)>`. The version and key id are authenticated, so changing
them or the ciphertext makes decryption fail.

Use the `EncryptedText` column type for an encrypted field. Such a column cannot be searched,
filtered or sorted in SQL, because the same text encrypts differently every time.

## Access log

Table `audit_events`, written only through `app.audit.service.record()`.

- `record()` adds to the caller's transaction. The caller commits, so a change and its log entry
  are saved together or not at all. Reads of clinical data must commit too.
- Database triggers reject update, delete and replace.
- There are no foreign keys, so entries outlive deleted users and clients.
- `detail` is for short codes such as a status or field name. Size limits catch mistakes, but they
  cannot recognise clinical text: never pass it in.

Logged so far: sign-ins and failures, logout, authenticator and trusted-device changes, password
changes, account changes, every opening or change of a client file, and every note opened, saved,
signed or added to.

## Signed notes

Signing locks a note. The service refuses changes, and database triggers refuse them too. Later
corrections are addenda, which can only be added. The admin's hard delete of a client is the one
way signed notes are removed.

## Limits of these protections

- Anyone who knows an account's password before its first sign-in can set up the authenticator.
  Do the first sign-in straight after `create-user`.
- Anyone who knows an email address can lock that account for 15 minutes by guessing.
- Run uvicorn with `--no-proxy-headers` unless a trusted proxy sits in front; otherwise a program
  on the same machine can fake its address. While everything is local, all browsers share one
  address. Hosting will need the proxy's address configured.
- Old sessions and sign-in attempts are not cleaned up yet.
- A hard delete removes the rows, but their bytes can remain in unused parts of the database file
  and in backups. Encrypted fields stay encrypted there; names and phone numbers do not.
- Search terms are part of the address. Run uvicorn with `--no-access-log` so that names and
  numbers are not printed or saved in server logs.
- The triggers stop the application and ordinary SQL. Someone who can edit the database file can
  drop them first.
- A migration that rebuilds `audit_events`, `therapy_sessions`, `session_notes` or `note_addenda`
  (Alembic batch mode) removes their triggers; it must create them again. `alembic downgrade` past revision `0002` deletes the log.
- An encrypted value is not tied to its row. Someone with write access to the database could move
  it to another record without detection.
- Encryption does not protect against someone who has both the running machine and `.env`.
- A move to PostgreSQL needs new triggers; migration `0002` refuses to run there until then.
