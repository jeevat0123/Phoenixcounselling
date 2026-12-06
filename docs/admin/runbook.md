# Admin runbook

How to run the records app day to day. Everything is on one computer for now. Commands run from
`admin-api/` unless they say otherwise. First-time installation: [README.md](README.md).

## Before real client details go in

1. **Encrypt the disk** of the computer that holds the database. Names, phone numbers and dates are
   stored plain; only the clinical text is encrypted. Check with `lsblk -f`: the system or home
   partition should show `crypto_LUKS` above it (or the home folder should use another encryption
   you know of). Turning this on usually means reinstalling the system.
2. **Save the key** from `ADMIN_DATA_KEYS` in `.env` in a password manager. Without it the notes
   cannot be read, even from a backup.
3. **Make a backup and restore it once**, following the steps below.
4. Replace any made-up account email with a real one (create a new account, disable the old).

## Start and stop

```bash
cd admin-api
uv run alembic upgrade head      # after pulling changes
uv run uvicorn app.main:create_app --factory --no-server-header --no-proxy-headers --no-access-log
```

In a second terminal, from the repository root:

```bash
npm start                        # then open http://localhost:4200/admin
```

Stop each with `Ctrl+C`. Check the API with <http://127.0.0.1:8000/api/health/ready>.

## Accounts

The admin creates accounts under **More, Accounts**. The temporary password is shown once; the
person sets up an authenticator and chooses their own password at the first sign-in. The first
account, and your own, are managed from the command line:

| Need                                 | Command                                                                                |
| ------------------------------------ | -------------------------------------------------------------------------------------- |
| First admin                          | `uv run phoenix-admin create-user --email ... --name "..." --role admin`               |
| Forgotten password (your own)        | `uv run phoenix-admin reset-password --email ...`                                      |
| Forgotten password (someone else's)  | `uv run phoenix-admin reset-password --email ... --temporary`                          |
| Lost or new phone                    | `uv run phoenix-admin reset-mfa --email ...`, then sign in straight away               |
| Someone should no longer have access | **Disable** on the Accounts screen, or `uv run phoenix-admin disable-user --email ...` |

A recovery code also gets a person in once without the phone.

## Back up

```bash
mkdir -p ~/phoenix-backups && chmod 700 ~/phoenix-backups
uv run phoenix-admin backup --to ~/phoenix-backups/phoenix-$(date +%F-%H%M).db
```

It is safe while the app is running and never overwrites a file. Do not copy the database file by
hand: recent changes may still be in the files beside it.

- Back up after every day with sessions.
- Keep a copy **off this computer**, on an encrypted drive. A backup holds names and phone numbers
  in plain text.
- Keep the key apart from the backups.
- Delete old copies according to how long the practice means to keep records.

## Restore

1. Stop the API.
2. Move the damaged database and its companion files aside, so that nothing is lost:

   ```bash
   mkdir -p data/old-$(date +%F-%H%M)
   mv data/phoenix-admin.db* data/old-$(date +%F-%H%M)/
   ```

3. Put the backup in place and bring it up to date:

   ```bash
   cp ~/phoenix-backups/<the backup>.db data/phoenix-admin.db
   chmod 600 data/phoenix-admin.db
   uv run alembic upgrade head
   ```

4. Start the API, sign in and open a client with a note. If the note does not open, `.env` does not
   hold the key that wrote it.

Anything entered after that backup is missing. Passwords, authenticators and disabled accounts are
also as they were then: check the Accounts screen.

## Change the encryption key

Add a second key and make it active, as described in [security.md](security.md). **Keep every old
key**: nothing re-encrypts what is already written, so removing one makes that text unreadable.

## A lost or stolen computer

If it held the database:

1. Assume that whoever has it can read the plain details, and, if the disk was not encrypted, the
   `.env` key and so every note.
2. On another computer: install ([README.md](README.md)), put the saved key in `.env`, restore the
   newest backup.
3. `reset-password` and `reset-mfa` for every account. This also ends all sessions and forgets all
   trusted devices.
4. Add a new key and make it active. This protects only what is written from now on.
5. Write down what happened and when, and find out whether the law requires you to tell the people
   affected and the authorities (in India, see the Digital Personal Data Protection Act).

If it was only a device that signed in (phone or second laptop): `reset-password` and `reset-mfa`
for that person.

## When something is wrong

| Sign                                              | Likely cause and fix                                           |
| ------------------------------------------------- | -------------------------------------------------------------- |
| "Cannot reach the server"                         | The API is not running                                         |
| "Settings are incomplete"                         | `.env` is missing or the command was not run from `admin-api/` |
| "The database is not ready"                       | Run `uv run alembic upgrade head`                              |
| "Too many failed attempts"                        | Wait 15 minutes                                                |
| The code is always refused                        | The phone's clock is wrong: set it to automatic                |
| Notes fail to open after a restore or `.env` edit | The key that wrote them is missing from `ADMIN_DATA_KEYS`      |
| `/admin` shows "page not found"                   | That is a production build; use `npm start`                    |
