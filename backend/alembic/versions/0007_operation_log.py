"""Create operation_log table for CRDT and time-travel

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-15

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "operation_log",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("entity_id", sa.String(), nullable=False),
        sa.Column("entity_type", sa.String(), nullable=False),
        sa.Column("op_type", sa.String(), nullable=False),
        sa.Column("field", sa.String(), nullable=True),
        sa.Column("old_value", sa.JSON(), nullable=True),
        sa.Column("new_value", sa.JSON(), nullable=True),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("vector_clock", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_operation_log_entity_timestamp", "operation_log", ["entity_id", "timestamp"])
    op.create_index("ix_operation_log_entity_type", "operation_log", ["entity_type"])


def downgrade() -> None:
    op.drop_index("ix_operation_log_entity_type", table_name="operation_log")
    op.drop_index("ix_operation_log_entity_timestamp", table_name="operation_log")
    op.drop_table("operation_log")
