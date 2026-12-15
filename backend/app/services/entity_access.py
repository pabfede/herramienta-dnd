"""Field-level access control: redact sensitive fields based on user role."""

from sqlalchemy.orm import sessionmaker

from app.db import engine_for
from app.models.entity_permission import AccessViolation, EntityPermission

# Fields that require DM/OWNER to see full content
SENSITIVE_FIELDS = {
    "session": {"notes"},
    "npc": {"secrets"},  # from custom_fields if present
    "location": {"history"},
}

# Permission hierarchy: who can see/edit
PERMISSION_LEVELS = {
    "PUBLIC": {"read"},  # Everyone
    "VISIBLE": {"read"},  # Assigned roles only
    "EDITABLE": {"read", "edit"},  # Can modify
    "OWNER_ONLY": set(),  # Only owner
}


def _get_entity_permission(
    campaign_id: str, entity_id: str, role: str
) -> str | None:
    """Get permission level for entity + role. Returns None if no explicit permission."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        perm = session.query(EntityPermission).filter(
            EntityPermission.entity_id == entity_id,
            EntityPermission.role == role,
        ).first()
        return perm.permission if perm else None
    finally:
        session.close()


def _get_default_permission(campaign_id: str, entity_id: str, role: str) -> str:
    """Get default permission for a role (campaign-level inheritance).

    For now: OWNER/DM see everything, PLAYER/VIEWER see VISIBLE.
    """
    if role in ("OWNER", "DM"):
        return "EDITABLE"
    elif role == "PLAYER":
        return "VISIBLE"
    else:  # VIEWER
        return "VISIBLE"


def _log_access_violation(
    campaign_id: str,
    entity_id: str,
    entity_type: str,
    user_id: str,
    user_name: str,
    action: str,
    reason: str,
) -> None:
    """Log denied access attempt."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        violation = AccessViolation(
            campaign_id=campaign_id,
            entity_id=entity_id,
            entity_type=entity_type,
            user_id=user_id,
            user_name=user_name,
            action=action,
            denied_reason=reason,
        )
        session.add(violation)
        session.commit()
    finally:
        session.close()


def can_access_entity(
    campaign_id: str,
    entity_id: str,
    entity_type: str,
    user_id: str,
    user_name: str,
    role: str,
    action: str,
) -> bool:
    """Check if user can perform action on entity. Logs violations."""
    perm = _get_entity_permission(campaign_id, entity_id, role)
    if perm is None:
        perm = _get_default_permission(campaign_id, entity_id, role)

    if perm == "OWNER_ONLY":
        _log_access_violation(
            campaign_id, entity_id, entity_type, user_id, user_name, action,
            "Entity is OWNER_ONLY"
        )
        return False

    if action == "edit" and perm == "VISIBLE":
        _log_access_violation(
            campaign_id, entity_id, entity_type, user_id, user_name, action,
            "No edit permission on VISIBLE entity"
        )
        return False

    return True


def redact_entity_fields(entity: dict, entity_type: str, role: str) -> dict:
    """Redact sensitive fields from entity based on role.

    Returns a copy with sensitive fields set to [REDACTED] for unauthorized roles.
    """
    sensitive = SENSITIVE_FIELDS.get(entity_type, set())
    if not sensitive:
        return entity

    # Only OWNER/DM see full details
    if role not in ("OWNER", "DM"):
        entity = entity.copy()  # Don't mutate original
        for field in sensitive:
            if field in entity and entity[field]:
                entity[field] = "[REDACTED]"
            # Check custom_fields too
            if field in entity.get("custom_fields", {}):
                custom = entity.get("custom_fields", {}).copy()
                custom[field] = "[REDACTED]"
                entity["custom_fields"] = custom

    return entity


def filter_accessible_entities(
    campaign_id: str,
    entities: list[dict],
    entity_type: str,
    user_id: str,
    user_name: str,
    role: str,
) -> list[dict]:
    """Filter entities user can see and redact sensitive fields.

    Args:
        entities: List of entity dicts
        entity_type: Type of entity (npc, location, session)
        role: User's role (OWNER, DM, PLAYER, VIEWER)

    Returns:
        Filtered and redacted list
    """
    result = []
    for entity in entities:
        if can_access_entity(
            campaign_id,
            entity["id"],
            entity_type,
            user_id,
            user_name,
            role,
            "read",
        ):
            result.append(redact_entity_fields(entity, entity_type, role))
    return result
