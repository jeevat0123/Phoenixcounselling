"""Access log, made append-only by triggers.

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REJECT = "BEGIN SELECT RAISE(ABORT, 'audit_events is append-only'); END"
TRIGGERS = (
    f"CREATE TRIGGER audit_events_no_update BEFORE UPDATE ON audit_events {REJECT}",
    f"CREATE TRIGGER audit_events_no_delete BEFORE DELETE ON audit_events {REJECT}",
    # INSERT OR REPLACE would otherwise overwrite a row without firing the delete trigger.
    "CREATE TRIGGER audit_events_no_replace BEFORE INSERT ON audit_events "  # noqa: S608
    f"WHEN EXISTS (SELECT 1 FROM audit_events WHERE id = NEW.id) {REJECT}",
)


def upgrade() -> None:
    if op.get_context().dialect.name != "sqlite":
        raise NotImplementedError("Write append-only triggers for this database first")
    op.create_table(
        "audit_events",
        sa.Column("at", sa.DateTime(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=True),
        sa.Column("entity_id", sa.Uuid(), nullable=True),
        sa.Column("client_id", sa.Uuid(), nullable=True),
        sa.Column("ip", sa.String(length=64), nullable=True),
        sa.Column("user_agent", sa.String(length=300), nullable=True),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_audit_events"),
    )
    for column in ("at", "user_id", "action", "client_id"):
        op.create_index(f"ix_audit_events_{column}", "audit_events", [column])
    for trigger in TRIGGERS:
        op.execute(trigger)


def downgrade() -> None:
    op.drop_table("audit_events")
