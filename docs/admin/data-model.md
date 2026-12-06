# Data model

Every table has a UUID `id`, `created_at` and `updated_at` (UTC). **Encrypted** columns use
`EncryptedText` and cannot be searched or sorted in SQL. Changes go through Alembic migrations in
`admin-api/migrations/versions/`.

## Clients

### clients

| Column                                                    | Notes                                                                                    |
| --------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `code`                                                    | `PC-0001`, unique, in order, never reused                                                |
| `full_name`, `phone`                                      | The only required details                                                                |
| `preferred_name`, `email`, `date_of_birth`                |                                                                                          |
| `gender`, `referral_source`                               | Free text                                                                                |
| `guardian_name`, `guardian_phone`                         |                                                                                          |
| `emergency_name`, `emergency_phone`, `emergency_relation` |                                                                                          |
| `presenting_concerns`                                     | Encrypted                                                                                |
| `status`                                                  | `enquiry`, `active`, `paused`, `closed`                                                  |
| `closed_at`, `closed_reason`                              | Set by closing; the reason is encrypted                                                  |
| `risk_flag`, `risk_details`                               | The details are encrypted                                                                |
| `tags`                                                    | List of up to 20 short strings                                                           |
| `ai_consent`, `ai_consent_at`, `ai_consent_scope`         | Dated when given, cleared when withdrawn. Not encrypted: no clinical detail in the scope |
| `created_by_id`                                           | The user who made the file                                                               |

Tables that belong to a client must delete with it (`ON DELETE CASCADE`).

### counters

`name`, `value`: the last client code number handed out.

## Sessions and notes

| Table              | Columns                                                                                                                                                                                              |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `therapy_sessions` | `client_id`, `starts_at`, `duration_minutes`, `mode`, `attendance`, `session_number` (unique per client), `external_ref` (for Calendly later)                                                        |
| `session_notes`    | `therapy_session_id` (one each), `client_shared`, `observations`, `interventions`, `plan_homework` (all encrypted), `risk_concern`, `status`, `version`, `signed_at`, `signed_by_id`, `ai_generated` |
| `note_addenda`     | `session_note_id`, `body` (encrypted), `created_by_id`                                                                                                                                               |

Triggers (migration `0005`) reject changing, deleting or replacing a signed note or an addendum,
and deleting a session whose note is signed. Deleting the whole client file removes them all.

## Accounts

| Table             | Columns                                                                                                                                                                     |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `users`           | `email` (unique), `full_name`, `role`, `password_hash`, `totp_secret` (encrypted), `totp_last_step`, `mfa_enabled_at`, `is_active`, `must_change_password`, `last_login_at` |
| `recovery_codes`  | `user_id`, `code_hash`, `used_at`                                                                                                                                           |
| `auth_sessions`   | `user_id`, `token_hash`, `state`, `last_seen_at`, `expires_at`, `ip`, `user_agent`, `revoked_at`                                                                            |
| `trusted_devices` | `user_id`, `token_hash`, `label`, `last_used_at`, `expires_at`, `revoked_at`                                                                                                |
| `login_attempts`  | `email`, `ip`, `step`, `succeeded`, `at`                                                                                                                                    |

## Access log

`audit_events`: `at`, `user_id`, `action`, `entity_type`, `entity_id`, `client_id`, `ip`,
`user_agent`, `detail`. Append-only, with no foreign keys ([security.md](security.md)).
