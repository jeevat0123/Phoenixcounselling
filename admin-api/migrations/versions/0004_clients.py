"""Client files and the counter behind their codes.

Revision ID: 0004
Revises: 0003
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _base() -> list[sa.Column]:  # type: ignore[type-arg]
    return [
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    ]


def _text(name: str, length: int | None = None, *, nullable: bool = True) -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(name, sa.String(length) if length else sa.Text(), nullable=nullable)


def upgrade() -> None:
    counters = op.create_table(
        "counters",
        *_base(),
        _text("name", 32, nullable=False),
        sa.Column("value", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_counters"),
        sa.UniqueConstraint("name", name="uq_counters_name"),
    )
    now = datetime.now(UTC).replace(tzinfo=None)
    op.bulk_insert(
        counters,
        [
            {
                "id": uuid.uuid4(),
                "created_at": now,
                "updated_at": now,
                "name": "client_code",
                "value": 0,
            }
        ],
    )
    op.create_table(
        "clients",
        *_base(),
        _text("code", 16, nullable=False),
        _text("full_name", 200, nullable=False),
        _text("preferred_name", 200),
        _text("phone", 32, nullable=False),
        _text("email", 254),
        sa.Column("date_of_birth", sa.Date(), nullable=True),
        _text("gender", 200),
        _text("guardian_name", 200),
        _text("guardian_phone", 32),
        _text("emergency_name", 200),
        _text("emergency_phone", 32),
        _text("emergency_relation", 200),
        _text("referral_source", 200),
        _text("presenting_concerns"),
        _text("status", 16, nullable=False),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        _text("closed_reason"),
        sa.Column("risk_flag", sa.Boolean(), nullable=False),
        _text("risk_details"),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("ai_consent", sa.Boolean(), nullable=False),
        sa.Column("ai_consent_at", sa.DateTime(), nullable=True),
        _text("ai_consent_scope"),
        sa.Column("created_by_id", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_clients"),
        sa.UniqueConstraint("code", name="uq_clients_code"),
        sa.ForeignKeyConstraint(
            ["created_by_id"], ["users.id"], name="fk_clients_created_by_id_users"
        ),
    )
    for column in ("full_name", "status"):
        op.create_index(f"ix_clients_{column}", "clients", [column])


def downgrade() -> None:
    op.drop_table("clients")
    op.drop_table("counters")
