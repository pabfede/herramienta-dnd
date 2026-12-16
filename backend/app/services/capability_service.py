"""Dynamic capability management: custom roles, capability inheritance, advanced access patterns."""

from datetime import UTC, datetime, timedelta
from typing import Optional
from sqlalchemy.orm import sessionmaker

from app.db import engine_for
from app.models.capability import (
    RoleCapability,
    CapabilityDefinition,
    DelegatedAccess,
    TimeLimitedAccess,
    ConditionalAccess,
    STANDARD_CAPABILITIES,
)


def get_role_capabilities(campaign_id: str, role: str, entity_type: str) -> set[str]:
    """Get all capabilities for a role on an entity type (including inherited)."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        capabilities = set()
        visited = set()

        def collect(r: str):
            if r in visited:
                return
            visited.add(r)

            rows = session.query(RoleCapability).filter(
                RoleCapability.role == r,
                RoleCapability.entity_type == entity_type,
            ).all()

            for row in rows:
                capabilities.add(row.capability)
                if row.inherits_from:
                    collect(row.inherits_from)

        collect(role)
        return capabilities
    finally:
        session.close()


def has_capability(campaign_id: str, role: str, entity_type: str, capability: str) -> bool:
    """Check if role has a specific capability on entity type."""
    return capability in get_role_capabilities(campaign_id, role, entity_type)


def set_role_capability(
    campaign_id: str,
    role: str,
    entity_type: str,
    capability: str,
    inherits_from: Optional[str] = None,
    created_by: str = "",
) -> RoleCapability:
    """Add a capability to a role (or define inheritance chain)."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        existing = session.query(RoleCapability).filter(
            RoleCapability.campaign_id == campaign_id,
            RoleCapability.role == role,
            RoleCapability.entity_type == entity_type,
            RoleCapability.capability == capability,
        ).first()

        if existing:
            if inherits_from is not None:
                existing.inherits_from = inherits_from
            session.commit()
            session.refresh(existing)
            return existing

        cap = RoleCapability(
            campaign_id=campaign_id,
            role=role,
            entity_type=entity_type,
            capability=capability,
            inherits_from=inherits_from,
            created_by=created_by,
        )
        session.add(cap)
        session.commit()
        session.refresh(cap)
        return cap
    finally:
        session.close()


def list_role_capabilities(campaign_id: str, role: str) -> list[RoleCapability]:
    """List all capabilities assigned to a role across all entity types."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        return session.query(RoleCapability).filter(
            RoleCapability.campaign_id == campaign_id,
            RoleCapability.role == role,
        ).all()
    finally:
        session.close()


def grant_delegated_access(
    campaign_id: str,
    delegator_id: str,
    delegate_id: str,
    capability: str,
    entity_type: Optional[str] = None,
    created_by: str = "",
) -> DelegatedAccess:
    """Grant User A's approval capability to User B (delegated access)."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        existing = session.query(DelegatedAccess).filter(
            DelegatedAccess.campaign_id == campaign_id,
            DelegatedAccess.delegator_id == delegator_id,
            DelegatedAccess.delegate_id == delegate_id,
            DelegatedAccess.capability == capability,
            DelegatedAccess.entity_type == entity_type,
        ).first()

        if existing:
            return existing

        access = DelegatedAccess(
            campaign_id=campaign_id,
            delegator_id=delegator_id,
            delegate_id=delegate_id,
            capability=capability,
            entity_type=entity_type,
            created_by=created_by,
        )
        session.add(access)
        session.commit()
        session.refresh(access)
        return access
    finally:
        session.close()


def has_delegated_capability(
    campaign_id: str,
    user_id: str,
    capability: str,
    entity_type: Optional[str] = None,
) -> bool:
    """Check if user has a capability via delegation."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        query = session.query(DelegatedAccess).filter(
            DelegatedAccess.campaign_id == campaign_id,
            DelegatedAccess.delegate_id == user_id,
            DelegatedAccess.capability == capability,
        )
        if entity_type:
            query = query.filter(DelegatedAccess.entity_type == entity_type)
        return query.first() is not None
    finally:
        session.close()


def grant_time_limited_access(
    campaign_id: str,
    user_id: str,
    capability: str,
    entity_type: str,
    duration_hours: int = 1,
    entity_id: Optional[str] = None,
    created_by: str = "",
) -> TimeLimitedAccess:
    """Grant temporary access that expires after duration."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        expires_at = datetime.now(UTC) + timedelta(hours=duration_hours)
        access = TimeLimitedAccess(
            campaign_id=campaign_id,
            user_id=user_id,
            entity_id=entity_id,
            entity_type=entity_type,
            capability=capability,
            expires_at=expires_at,
            created_by=created_by,
        )
        session.add(access)
        session.commit()
        session.refresh(access)
        return access
    finally:
        session.close()


def has_time_limited_access(
    campaign_id: str,
    user_id: str,
    capability: str,
    entity_type: str,
    entity_id: Optional[str] = None,
) -> bool:
    """Check if user has active time-limited access to capability."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        now = datetime.now(UTC)
        query = session.query(TimeLimitedAccess).filter(
            TimeLimitedAccess.campaign_id == campaign_id,
            TimeLimitedAccess.user_id == user_id,
            TimeLimitedAccess.capability == capability,
            TimeLimitedAccess.entity_type == entity_type,
            TimeLimitedAccess.expires_at > now,
            TimeLimitedAccess.revoked_at.is_(None),
        )
        if entity_id:
            query = query.filter((TimeLimitedAccess.entity_id == entity_id) | (TimeLimitedAccess.entity_id.is_(None)))
        return query.first() is not None
    finally:
        session.close()


def revoke_time_limited_access(campaign_id: str, access_id: str) -> Optional[TimeLimitedAccess]:
    """Revoke a time-limited access grant."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        access = session.query(TimeLimitedAccess).filter(
            TimeLimitedAccess.campaign_id == campaign_id,
            TimeLimitedAccess.id == access_id,
        ).first()
        if access:
            access.revoked_at = datetime.now(UTC)
            session.commit()
            session.refresh(access)
        return access
    finally:
        session.close()


def set_conditional_access(
    campaign_id: str,
    role: str,
    entity_type: str,
    capability: str,
    condition_type: str,
    condition_value: str,
    created_by: str = "",
) -> ConditionalAccess:
    """Set a condition under which a capability is available."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        existing = session.query(ConditionalAccess).filter(
            ConditionalAccess.campaign_id == campaign_id,
            ConditionalAccess.role == role,
            ConditionalAccess.entity_type == entity_type,
            ConditionalAccess.capability == capability,
            ConditionalAccess.condition_type == condition_type,
        ).first()

        if existing:
            existing.condition_value = condition_value
            session.commit()
            session.refresh(existing)
            return existing

        access = ConditionalAccess(
            campaign_id=campaign_id,
            role=role,
            entity_type=entity_type,
            capability=capability,
            condition_type=condition_type,
            condition_value=condition_value,
            created_by=created_by,
        )
        session.add(access)
        session.commit()
        session.refresh(access)
        return access
    finally:
        session.close()


def get_conditional_access(campaign_id: str, role: str, entity_type: str) -> list[ConditionalAccess]:
    """Get all conditional access rules for a role on entity type."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        return session.query(ConditionalAccess).filter(
            ConditionalAccess.campaign_id == campaign_id,
            ConditionalAccess.role == role,
            ConditionalAccess.entity_type == entity_type,
            ConditionalAccess.enabled.is_(True),
        ).all()
    finally:
        session.close()


# Capability presets: pre-defined role templates for quick setup
CAPABILITY_PRESETS = {
    "observer": {
        "description": "Read-only observer: can view all content",
        "capabilities": {
            "npc": ["read_npc", "view_npc_audit"],
            "location": ["read_location", "view_location_audit"],
            "session": ["read_session", "view_session_audit"],
            "faction": ["read_faction", "view_faction_audit"],
            "encounter": ["read_encounter", "view_encounter_audit"],
            "campaign": ["read_campaign", "view_campaign_audit"],
        },
    },
    "contributor": {
        "description": "Can create and edit content, cannot delete or approve",
        "capabilities": {
            "npc": ["create_npc", "read_npc", "edit_npc"],
            "location": ["create_location", "read_location", "edit_location"],
            "session": ["create_session", "read_session", "edit_session", "edit_session_notes"],
            "faction": ["create_faction", "read_faction", "edit_faction"],
            "encounter": ["create_encounter", "read_encounter", "edit_encounter"],
            "campaign": ["read_campaign"],
        },
    },
    "moderator": {
        "description": "Can approve changes, manage content, see secrets",
        "capabilities": {
            "npc": ["create_npc", "read_npc", "edit_npc", "edit_npc_secrets", "approve_npc_changes"],
            "location": ["create_location", "read_location", "edit_location", "edit_location_secrets", "approve_location_changes"],
            "session": ["create_session", "read_session", "edit_session", "edit_session_notes", "edit_session_log", "approve_session_changes"],
            "faction": ["create_faction", "read_faction", "edit_faction", "edit_faction_secrets", "approve_faction_changes"],
            "encounter": ["create_encounter", "read_encounter", "edit_encounter", "approve_encounter_changes"],
            "campaign": ["read_campaign"],
        },
    },
}


def apply_preset_to_role(campaign_id: str, role: str, preset_name: str, created_by: str = "") -> bool:
    """Apply a capability preset to a custom role. Returns True if successful."""
    if preset_name not in CAPABILITY_PRESETS:
        return False

    preset = CAPABILITY_PRESETS[preset_name]
    for entity_type, capabilities in preset["capabilities"].items():
        for capability in capabilities:
            set_role_capability(campaign_id, role, entity_type, capability, created_by=created_by)
    return True


def list_presets() -> dict:
    """List available capability presets with descriptions."""
    return {
        name: {
            "description": preset["description"],
            "capability_count": sum(len(caps) for caps in preset["capabilities"].values()),
        }
        for name, preset in CAPABILITY_PRESETS.items()
    }
