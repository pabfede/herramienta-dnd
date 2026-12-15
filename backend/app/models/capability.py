"""Dynamic role capabilities: custom roles with granular 50+ capabilities per entity type."""

import uuid
from datetime import UTC, datetime
from sqlalchemy import DateTime, String, Index, UniqueConstraint, JSON, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


# Standard 50+ capabilities across entity types
STANDARD_CAPABILITIES = {
    "npc": [
        "create_npc", "read_npc", "edit_npc", "delete_npc",
        "edit_npc_secrets", "edit_npc_history", "edit_npc_relations",
        "approve_npc_changes", "view_npc_audit",
    ],
    "location": [
        "create_location", "read_location", "edit_location", "delete_location",
        "edit_location_history", "edit_location_secrets", "approve_location_changes",
        "view_location_audit",
    ],
    "session": [
        "create_session", "read_session", "edit_session", "delete_session",
        "edit_session_notes", "edit_session_log", "approve_session_changes",
        "view_session_audit", "log_encounter",
    ],
    "faction": [
        "create_faction", "read_faction", "edit_faction", "delete_faction",
        "edit_faction_secrets", "approve_faction_changes", "view_faction_audit",
    ],
    "encounter": [
        "create_encounter", "read_encounter", "edit_encounter", "delete_encounter",
        "approve_encounter_changes", "view_encounter_audit",
    ],
    "campaign": [
        "read_campaign", "edit_campaign", "manage_permissions", "manage_capabilities",
        "manage_delegated_access", "manage_time_limited_access", "view_campaign_audit",
    ],
}


class RoleCapability(Base):
    """Maps a custom role to its capabilities. Supports inheritance from parent roles."""

    __tablename__ = "role_capability"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    campaign_id: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)  # Custom role name
    entity_type: Mapped[str] = mapped_column(String, nullable=False)  # npc, location, session, etc.
    capability: Mapped[str] = mapped_column(String, nullable=False)  # e.g., "create_npc"
    inherits_from: Mapped[str | None] = mapped_column(String, nullable=True)  # Parent role for inheritance
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    created_by: Mapped[str] = mapped_column(String, nullable=False)

    __table_args__ = (
        UniqueConstraint("campaign_id", "role", "entity_type", "capability", name="uq_role_capability"),
        Index("ix_role_capability_campaign", "campaign_id"),
        Index("ix_role_capability_role", "role"),
        Index("ix_role_capability_entity", "entity_type"),
    )


class CapabilityDefinition(Base):
    """Define available capabilities per entity type (reference/cache)."""

    __tablename__ = "capability_definition"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    entity_type: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    capabilities: Mapped[dict] = mapped_column(JSON, nullable=False)  # {capability: description}
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))


class DelegatedAccess(Base):
    """Delegated access: User A grants User B permission to approve changes on behalf of A."""

    __tablename__ = "delegated_access"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    campaign_id: Mapped[str] = mapped_column(String, nullable=False)
    delegator_id: Mapped[str] = mapped_column(String, nullable=False)  # User granting access
    delegate_id: Mapped[str] = mapped_column(String, nullable=False)  # User receiving access
    entity_type: Mapped[str | None] = mapped_column(String, nullable=True)  # Restrict to entity type or None for all
    capability: Mapped[str] = mapped_column(String, nullable=False)  # Specific capability being delegated
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    created_by: Mapped[str] = mapped_column(String, nullable=False)

    __table_args__ = (
        UniqueConstraint("campaign_id", "delegator_id", "delegate_id", "capability", "entity_type", name="uq_delegated_access"),
        Index("ix_delegated_access_campaign", "campaign_id"),
        Index("ix_delegated_access_delegator", "delegator_id"),
        Index("ix_delegated_access_delegate", "delegate_id"),
    )


class TimeLimitedAccess(Base):
    """Time-limited access: Grant access that expires after a duration or at a specific time."""

    __tablename__ = "time_limited_access"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    campaign_id: Mapped[str] = mapped_column(String, nullable=False)
    user_id: Mapped[str] = mapped_column(String, nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String, nullable=True)  # Specific entity or None for campaign-wide
    entity_type: Mapped[str] = mapped_column(String, nullable=False)  # npc, location, etc.
    capability: Mapped[str] = mapped_column(String, nullable=False)  # e.g., "edit_npc"
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    created_by: Mapped[str] = mapped_column(String, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_time_limited_access_campaign", "campaign_id"),
        Index("ix_time_limited_access_user", "user_id"),
        Index("ix_time_limited_access_expires", "expires_at"),
    )


class ConditionalAccess(Base):
    """Conditional access: Grant access based on campaign state (e.g., member count < 10)."""

    __tablename__ = "conditional_access"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    campaign_id: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)  # Role affected by condition
    entity_type: Mapped[str] = mapped_column(String, nullable=False)
    capability: Mapped[str] = mapped_column(String, nullable=False)
    condition_type: Mapped[str] = mapped_column(String, nullable=False)  # "member_count", "campaign_size", "custom"
    condition_value: Mapped[str] = mapped_column(String, nullable=False)  # e.g., "<10", ">5", JSON condition
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    created_by: Mapped[str] = mapped_column(String, nullable=False)

    __table_args__ = (
        Index("ix_conditional_access_campaign", "campaign_id"),
        Index("ix_conditional_access_role", "role"),
        Index("ix_conditional_access_entity", "entity_type"),
    )


class EncryptedAttribute(Base):
    """Track which attributes are encrypted and their encryption metadata."""

    __tablename__ = "encrypted_attribute"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    campaign_id: Mapped[str] = mapped_column(String, nullable=False)
    entity_id: Mapped[str] = mapped_column(String, nullable=False)
    entity_type: Mapped[str] = mapped_column(String, nullable=False)
    attribute_name: Mapped[str] = mapped_column(String, nullable=False)  # e.g., "secrets", "notes", "history"
    encrypted_value: Mapped[str] = mapped_column(String, nullable=False)  # Base64-encoded cipher text
    iv: Mapped[str] = mapped_column(String, nullable=False)  # Base64-encoded IV
    user_id: Mapped[str] = mapped_column(String, nullable=False)  # User who encrypted (may be DM for field)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    __table_args__ = (
        UniqueConstraint("entity_id", "attribute_name", name="uq_encrypted_attribute"),
        Index("ix_encrypted_attribute_campaign", "campaign_id"),
        Index("ix_encrypted_attribute_entity", "entity_id", "entity_type"),
    )
