"""Entity-level access control: per-role visibility for individual entities."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class EntityPermission(Base):
    """Entity-level permissions: entity_id + role → permission level (VISIBLE, EDITABLE, OWNER_ONLY, PUBLIC)."""

    __tablename__ = "entity_permission"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    campaign_id: Mapped[str] = mapped_column(String, nullable=False)
    entity_id: Mapped[str] = mapped_column(String, nullable=False)
    entity_type: Mapped[str] = mapped_column(String, nullable=False)  # e.g., "npc", "location", "session"
    role: Mapped[str] = mapped_column(String, nullable=False)  # OWNER, DM, PLAYER, VIEWER
    permission: Mapped[str] = mapped_column(String, nullable=False)  # VISIBLE, EDITABLE, OWNER_ONLY, PUBLIC
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    created_by: Mapped[str] = mapped_column(String, nullable=False)

    __table_args__ = (
        UniqueConstraint("entity_id", "role", name="uq_entity_permission_role"),
        Index("ix_entity_permission_campaign", "campaign_id"),
        Index("ix_entity_permission_entity", "entity_id", "entity_type"),
    )


class AccessViolation(Base):
    """Access attempt log: failed permission checks for detection of unauthorized access patterns."""

    __tablename__ = "access_violation"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    campaign_id: Mapped[str] = mapped_column(String, nullable=False)
    entity_id: Mapped[str] = mapped_column(String, nullable=False)
    entity_type: Mapped[str] = mapped_column(String, nullable=False)
    user_id: Mapped[str] = mapped_column(String, nullable=False)
    user_name: Mapped[str] = mapped_column(String, nullable=False)
    action: Mapped[str] = mapped_column(String, nullable=False)  # "read", "edit", "delete"
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    denied_reason: Mapped[str | None] = mapped_column(String, nullable=True)

    __table_args__ = (
        Index("ix_access_violation_campaign", "campaign_id"),
        Index("ix_access_violation_entity", "entity_id", "entity_type"),
        Index("ix_access_violation_user", "user_id"),
        Index("ix_access_violation_timestamp", "timestamp"),
    )
