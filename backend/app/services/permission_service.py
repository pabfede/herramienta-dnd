"""Permission system: role-based access control and permission management."""

from typing import Optional
from sqlalchemy.orm import Session, sessionmaker

from app.models.permission import Permission, AuditLog
from app.db import engine_for, session_for
from datetime import UTC, datetime


ROLE_HIERARCHY = {
    "OWNER": {"create", "read", "update", "delete", "comment", "share", "manage_permissions"},
    "DM": {"create", "read", "update", "comment", "share"},
    "PLAYER": {"read", "update", "comment"},
    "VIEWER": {"read", "comment"},
}


def get_role(campaign_id: str, user_id: str) -> Optional[str]:
    """Get the user's role on a campaign. Returns None if no access."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        perm = session.query(Permission).filter(
            Permission.campaign_id == campaign_id,
            Permission.user_id == user_id,
        ).first()
        return perm.role if perm else None
    finally:
        session.close()


def has_permission(campaign_id: str, user_id: str, action: str) -> bool:
    """Check if user can perform action on campaign."""
    role = get_role(campaign_id, user_id)
    if not role:
        return False
    return action in ROLE_HIERARCHY.get(role, set())


def set_role(campaign_id: str, user_id: str, user_name: str, role: str, created_by: str) -> Permission:
    """Grant user a role on a campaign. Overwrites existing role."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        existing = session.query(Permission).filter(
            Permission.campaign_id == campaign_id,
            Permission.user_id == user_id,
        ).first()

        if existing:
            existing.role = role
            existing.user_name = user_name
        else:
            existing = Permission(
                campaign_id=campaign_id,
                user_id=user_id,
                user_name=user_name,
                role=role,
                created_by=created_by,
            )
            session.add(existing)

        session.commit()
        session.refresh(existing)
        return existing
    finally:
        session.close()


def list_permissions(campaign_id: str) -> list[Permission]:
    """List all users and their roles on a campaign."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        return session.query(Permission).filter(
            Permission.campaign_id == campaign_id,
        ).all()
    finally:
        session.close()


def log_audit(
    campaign_id: str,
    entity_id: str,
    entity_type: str,
    change_type: str,
    old_state: Optional[dict],
    new_state: Optional[dict],
    user_id: str,
    user_name: str,
    reason: Optional[str] = None,
) -> AuditLog:
    """Log a change to the audit trail."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        log = AuditLog(
            campaign_id=campaign_id,
            entity_id=entity_id,
            entity_type=entity_type,
            change_type=change_type,
            old_state=old_state,
            new_state=new_state,
            user_id=user_id,
            user_name=user_name,
            reason=reason,
        )
        session.add(log)
        session.commit()
        session.refresh(log)
        return log
    finally:
        session.close()


def get_audit_log(
    campaign_id: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    user_id: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[AuditLog]:
    """Query audit log with filters."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        query = session.query(AuditLog).filter(AuditLog.campaign_id == campaign_id)

        if entity_type:
            query = query.filter(AuditLog.entity_type == entity_type)
        if entity_id:
            query = query.filter(AuditLog.entity_id == entity_id)
        if user_id:
            query = query.filter(AuditLog.user_id == user_id)

        return query.order_by(AuditLog.timestamp.desc()).limit(limit).offset(offset).all()
    finally:
        session.close()


def approve_change(audit_log_id: str, campaign_id: str, approved_by: str) -> Optional[AuditLog]:
    """Mark an audit log entry as approved."""
    engine = engine_for(campaign_id)
    session_factory = sessionmaker(bind=engine)
    session = session_factory()
    try:
        log = session.query(AuditLog).filter(AuditLog.id == audit_log_id).first()
        if log:
            log.approved_by = approved_by
            log.approved_at = datetime.now(UTC)
            session.commit()
            session.refresh(log)
        return log
    finally:
        session.close()
