# Admin security

The requirements are in [plan.md](plan.md), section 3. This page describes what is built so far:
field encryption and the access log. Accounts and login arrive in step 3.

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

Nothing writes to the log yet; login and client actions will from step 3.

## Limits of these protections

- The triggers stop the application and ordinary SQL. Someone who can edit the database file can
  drop them first.
- A migration that rebuilds `audit_events` (Alembic batch mode) removes its triggers; it must
  create them again. `alembic downgrade` past revision `0002` deletes the log.
- An encrypted value is not tied to its row. Someone with write access to the database could move
  it to another record without detection.
- Encryption does not protect against someone who has both the running machine and `.env`.
- A move to PostgreSQL needs new triggers; migration `0002` refuses to run there until then.
