"""sync: add performance indexes for multi-client sync

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-15

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Add composite index on entity_type, timestamp for faster queries
    op.create_index(
        "ix_sync_log_entity_type_timestamp",
        "sync_log",
        ["entity_type", "timestamp"],
    )
    # Add index on entity_id for specific entity lookups
    op.create_index("ix_sync_log_entity_id", "sync_log", ["entity_id"])


def downgrade() -> None:
    op.drop_index("ix_sync_log_entity_id", "sync_log")
    op.drop_index("ix_sync_log_entity_type_timestamp", "sync_log")
