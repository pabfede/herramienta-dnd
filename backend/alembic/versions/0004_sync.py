"""sync: add version field and sync_log table

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-15

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Add version column to all entity tables
    op.add_column("campaign", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("npc", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("location", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("faction", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("encounter", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("session", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("system", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("link", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))

    # Create sync_log table
    op.create_table(
        "sync_log",
        sa.Column("entity_id", sa.String(), primary_key=True),
        sa.Column("entity_type", sa.String(), primary_key=True),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), primary_key=True),
    )
    op.create_index("ix_sync_log_timestamp", "sync_log", ["timestamp"])


def downgrade() -> None:
    op.drop_index("ix_sync_log_timestamp", "sync_log")
    op.drop_table("sync_log")
    op.drop_column("link", "version")
    op.drop_column("system", "version")
    op.drop_column("session", "version")
    op.drop_column("encounter", "version")
    op.drop_column("faction", "version")
    op.drop_column("location", "version")
    op.drop_column("npc", "version")
    op.drop_column("campaign", "version")
