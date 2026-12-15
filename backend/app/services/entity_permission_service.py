"""Entity permission CRUD and access violation queries."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import sessionmaker

from app.db import engine_for
from app.models.entity_permission import AccessViolation, EntityPermission


def set_entity_permission(
    campaign_id: str,
    entity_id: str,
    entity_type: str,
    role: str,
    permission: str,
    created_by: str,
) -> EntityPermission:
    """Set entity-level permission for a role. Overwrites existing."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        existing = session.query(EntityPermission).filter(
            EntityPermission.entity_id == entity_id,
            EntityPermission.role == role,
        ).first()

        if existing:
            existing.permission = permission
        else:
            existing = EntityPermission(
                campaign_id=campaign_id,
                entity_id=entity_id,
                entity_type=entity_type,
                role=role,
                permission=permission,
                created_by=created_by,
            )
            session.add(existing)

        session.commit()
        session.refresh(existing)
        return existing
    finally:
        session.close()


def get_entity_permissions(
    campaign_id: str, entity_id: str
) -> list[EntityPermission]:
    """List all role permissions for an entity."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        return session.query(EntityPermission).filter(
            EntityPermission.entity_id == entity_id,
        ).all()
    finally:
        session.close()


def get_access_violations(
    campaign_id: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    user_id: str | None = None,
    minutes_ago: int = 60,
    limit: int = 100,
    offset: int = 0,
) -> list[AccessViolation]:
    """Query access violations with optional filters.

    Args:
        minutes_ago: Only return violations from last N minutes (default 60)
        limit, offset: Pagination
    """
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        cutoff = datetime.now(UTC) - timedelta(minutes=minutes_ago)
        query = session.query(AccessViolation).filter(
            AccessViolation.campaign_id == campaign_id,
            AccessViolation.timestamp >= cutoff,
        )

        if entity_type:
            query = query.filter(AccessViolation.entity_type == entity_type)
        if entity_id:
            query = query.filter(AccessViolation.entity_id == entity_id)
        if user_id:
            query = query.filter(AccessViolation.user_id == user_id)

        return query.order_by(AccessViolation.timestamp.desc()).limit(limit).offset(offset).all()
    finally:
        session.close()
