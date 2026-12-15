"""sync: add user attribution for change tracking

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-15

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sync_log", sa.Column("user_id", sa.String, nullable=True))
    op.add_column("sync_log", sa.Column("user_name", sa.String, nullable=True))


def downgrade() -> None:
    op.drop_column("sync_log", "user_name")
    op.drop_column("sync_log", "user_id")
