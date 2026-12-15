"""Create permission and audit_log tables for RBAC and audit trails

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-15

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # permission table with unique constraint in creation (SQLite-safe)
    op.create_table(
        "permission",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("campaign_id", sa.String(), nullable=False),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("user_name", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "user_id", name="uq_permission_campaign_user"),
    )
    op.create_index("ix_permission_campaign", "permission", ["campaign_id"])
    op.create_index("ix_permission_user", "permission", ["user_id"])

    # audit_log table
    op.create_table(
        "audit_log",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("campaign_id", sa.String(), nullable=False),
        sa.Column("entity_id", sa.String(), nullable=False),
        sa.Column("entity_type", sa.String(), nullable=False),
        sa.Column("change_type", sa.String(), nullable=False),
        sa.Column("old_state", sa.JSON(), nullable=True),
        sa.Column("new_state", sa.JSON(), nullable=True),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("user_name", sa.String(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(), nullable=True),
        sa.Column("approved_by", sa.String(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_campaign", "audit_log", ["campaign_id"])
    op.create_index("ix_audit_entity", "audit_log", ["entity_id", "entity_type"])
    op.create_index("ix_audit_timestamp", "audit_log", ["timestamp"])
    op.create_index("ix_audit_user", "audit_log", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_audit_user", table_name="audit_log")
    op.drop_index("ix_audit_timestamp", table_name="audit_log")
    op.drop_index("ix_audit_entity", table_name="audit_log")
    op.drop_index("ix_audit_campaign", table_name="audit_log")
    op.drop_table("audit_log")

    op.drop_index("ix_permission_user", table_name="permission")
    op.drop_index("ix_permission_campaign", table_name="permission")
    op.drop_table("permission")
