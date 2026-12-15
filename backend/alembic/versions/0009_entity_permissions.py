"""Create entity_permission and access_violation tables for entity-level ACLs

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-15

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # entity_permission table: entity_id + role → permission level
    op.create_table(
        "entity_permission",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("campaign_id", sa.String(), nullable=False),
        sa.Column("entity_id", sa.String(), nullable=False),
        sa.Column("entity_type", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("permission", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("entity_id", "role", name="uq_entity_permission_role"),
    )
    op.create_index("ix_entity_permission_campaign", "entity_permission", ["campaign_id"])
    op.create_index("ix_entity_permission_entity", "entity_permission", ["entity_id", "entity_type"])

    # access_violation table: failed permission checks
    op.create_table(
        "access_violation",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("campaign_id", sa.String(), nullable=False),
        sa.Column("entity_id", sa.String(), nullable=False),
        sa.Column("entity_type", sa.String(), nullable=False),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("user_name", sa.String(), nullable=False),
        sa.Column("action", sa.String(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("denied_reason", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_access_violation_campaign", "access_violation", ["campaign_id"])
    op.create_index("ix_access_violation_entity", "access_violation", ["entity_id", "entity_type"])
    op.create_index("ix_access_violation_user", "access_violation", ["user_id"])
    op.create_index("ix_access_violation_timestamp", "access_violation", ["timestamp"])


def downgrade() -> None:
    op.drop_index("ix_access_violation_timestamp", table_name="access_violation")
    op.drop_index("ix_access_violation_user", table_name="access_violation")
    op.drop_index("ix_access_violation_entity", table_name="access_violation")
    op.drop_index("ix_access_violation_campaign", table_name="access_violation")
    op.drop_table("access_violation")

    op.drop_index("ix_entity_permission_entity", table_name="entity_permission")
    op.drop_index("ix_entity_permission_campaign", table_name="entity_permission")
    op.drop_table("entity_permission")
