"""
Role-based access control. Tracks who has which role on which campaigns.
Roles: OWNER, DM, PLAYER, VIEWER
"""

import uuid
from datetime import UTC, datetime
from sqlalchemy import DateTime, String, Index, UniqueConstraint, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Permission(Base):
    """Campaign-level role assignment: user_id + campaign_id → role"""

    __tablename__ = "permission"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    campaign_id: Mapped[str] = mapped_column(String, nullable=False)
    user_id: Mapped[str] = mapped_column(String, nullable=False)
    user_name: Mapped[str] = mapped_column(String, nullable=False)  # Denormalized for display
    role: Mapped[str] = mapped_column(String, nullable=False)  # OWNER, DM, PLAYER, VIEWER
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    created_by: Mapped[str] = mapped_column(String, nullable=False)  # Who assigned this role

    __table_args__ = (
        UniqueConstraint("campaign_id", "user_id", name="uq_permission_campaign_user"),
        Index("ix_permission_campaign", "campaign_id"),
        Index("ix_permission_user", "user_id"),
    )


class AuditLog(Base):
    """Immutable audit trail: who changed what, when, and what it was before/after."""

    __tablename__ = "audit_log"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    campaign_id: Mapped[str] = mapped_column(String, nullable=False)
    entity_id: Mapped[str] = mapped_column(String, nullable=False)
    entity_type: Mapped[str] = mapped_column(String, nullable=False)  # e.g., "npc", "location"
    change_type: Mapped[str] = mapped_column(String, nullable=False)  # "create", "update", "delete", "approve", "reject"
    old_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    new_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    user_id: Mapped[str] = mapped_column(String, nullable=False)  # Who made the change
    user_name: Mapped[str] = mapped_column(String, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    reason: Mapped[str | None] = mapped_column(String, nullable=True)
    approved_by: Mapped[str | None] = mapped_column(String, nullable=True)  # For approval workflow
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_audit_campaign", "campaign_id"),
        Index("ix_audit_entity", "entity_id", "entity_type"),
        Index("ix_audit_timestamp", "timestamp"),
        Index("ix_audit_user", "user_id"),
    )
