"""Therapy sessions, notes and addenda. Triggers keep signed notes unchangeable.

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SIGNED = "BEGIN SELECT RAISE(ABORT, 'a signed note cannot change'); END"
# While a client file is being deleted, the parent row is already gone when these run, so the
# cascade is allowed; removing a signed note, its addenda or its session on its own is not.
TRIGGERS = (
    "CREATE TRIGGER session_notes_signed_no_update BEFORE UPDATE ON session_notes "
    f"WHEN OLD.status = 'signed' {SIGNED}",
    "CREATE TRIGGER session_notes_signed_no_delete BEFORE DELETE ON session_notes "
    "WHEN OLD.status = 'signed' AND EXISTS "
    f"(SELECT 1 FROM therapy_sessions WHERE id = OLD.therapy_session_id) {SIGNED}",
    # INSERT OR REPLACE would otherwise overwrite a note without firing the triggers above.
    "CREATE TRIGGER session_notes_signed_no_replace BEFORE INSERT ON session_notes "
    "WHEN EXISTS (SELECT 1 FROM session_notes WHERE status = 'signed' AND "
    f"(id = NEW.id OR therapy_session_id = NEW.therapy_session_id)) {SIGNED}",
    "CREATE TRIGGER therapy_sessions_signed_no_delete BEFORE DELETE ON therapy_sessions "
    "WHEN EXISTS (SELECT 1 FROM clients WHERE id = OLD.client_id) AND EXISTS "
    "(SELECT 1 FROM session_notes WHERE therapy_session_id = OLD.id AND status = 'signed') "
    f"{SIGNED}",
    f"CREATE TRIGGER note_addenda_no_update BEFORE UPDATE ON note_addenda {SIGNED}",
    "CREATE TRIGGER note_addenda_no_delete BEFORE DELETE ON note_addenda WHEN EXISTS "
    f"(SELECT 1 FROM session_notes WHERE id = OLD.session_note_id) {SIGNED}",
    "CREATE TRIGGER note_addenda_no_replace BEFORE INSERT ON note_addenda "
    f"WHEN EXISTS (SELECT 1 FROM note_addenda WHERE id = NEW.id) {SIGNED}",
)


def _base() -> list[sa.Column]:  # type: ignore[type-arg]
    return [
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    ]


def _parent(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=f"fk_{table}_{column}_{target}", ondelete="CASCADE"
    )


def _user(table: str, column: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([column], ["users.id"], name=f"fk_{table}_{column}_users")


def upgrade() -> None:
    if op.get_context().dialect.name != "sqlite":
        raise NotImplementedError("Write signed-note triggers for this database first")
    op.create_table(
        "therapy_sessions",
        *_base(),
        sa.Column("client_id", sa.Uuid(), nullable=False),
        sa.Column("starts_at", sa.DateTime(), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("mode", sa.String(16), nullable=False),
        sa.Column("attendance", sa.String(16), nullable=False),
        sa.Column("session_number", sa.Integer(), nullable=False),
        sa.Column("external_ref", sa.String(255), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_therapy_sessions"),
        sa.UniqueConstraint(
            "client_id", "session_number", name="uq_therapy_sessions_client_id_session_number"
        ),
        _parent("therapy_sessions", "client_id", "clients"),
    )
    op.create_table(
        "session_notes",
        *_base(),
        sa.Column("therapy_session_id", sa.Uuid(), nullable=False),
        sa.Column("client_shared", sa.Text(), nullable=True),
        sa.Column("observations", sa.Text(), nullable=True),
        sa.Column("interventions", sa.Text(), nullable=True),
        sa.Column("plan_homework", sa.Text(), nullable=True),
        sa.Column("risk_concern", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("signed_at", sa.DateTime(), nullable=True),
        sa.Column("signed_by_id", sa.Uuid(), nullable=True),
        sa.Column("ai_generated", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_session_notes"),
        sa.UniqueConstraint("therapy_session_id", name="uq_session_notes_therapy_session_id"),
        _parent("session_notes", "therapy_session_id", "therapy_sessions"),
        _user("session_notes", "signed_by_id"),
    )
    op.create_table(
        "note_addenda",
        *_base(),
        sa.Column("session_note_id", sa.Uuid(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_note_addenda"),
        _parent("note_addenda", "session_note_id", "session_notes"),
        _user("note_addenda", "created_by_id"),
    )
    for column in ("client_id", "starts_at"):
        op.create_index(f"ix_therapy_sessions_{column}", "therapy_sessions", [column])
    op.create_index("ix_note_addenda_session_note_id", "note_addenda", ["session_note_id"])
    for trigger in TRIGGERS:
        op.execute(trigger)


def downgrade() -> None:
    # Children first. Triggers go with their tables; drop the delete guards before emptying.
    for trigger in TRIGGERS:
        op.execute(f"DROP TRIGGER IF EXISTS {trigger.split()[2]}")
    for table in ("note_addenda", "session_notes", "therapy_sessions"):
        op.drop_table(table)
