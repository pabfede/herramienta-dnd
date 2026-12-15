"""Permission management and audit log endpoints."""

from typing import Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict

from app.services import permission_service, entity_permission_service
from app.schemas.entity_permission import EntityPermissionSet, EntityPermissionRead, AccessViolationRead
from app.errors import CampaignNotFoundError

router = APIRouter(prefix="/api/campaigns", tags=["permissions"])


class PermissionAssign(BaseModel):
    user_id: str
    user_name: str
    role: str  # OWNER, DM, PLAYER, VIEWER
    assigned_by: str  # Current user


class PermissionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    campaign_id: str
    user_id: str
    user_name: str
    role: str
    created_at: datetime
    created_by: str


class AuditLogEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    campaign_id: str
    entity_id: str
    entity_type: str
    change_type: str
    old_state: Optional[dict] = None
    new_state: Optional[dict] = None
    user_id: str
    user_name: str
    timestamp: datetime
    reason: Optional[str] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None


@router.patch("/{campaign_id}/permissions", response_model=PermissionRead)
def set_permission(campaign_id: str, data: PermissionAssign) -> PermissionRead:
    """Grant or update user's role on campaign. Requires OWNER role."""
    # Optional: Check that the caller is an OWNER (skip if they have no role yet - bootstrapping)
    caller_role = permission_service.get_role(campaign_id, data.assigned_by)
    if caller_role and not permission_service.has_permission(campaign_id, data.assigned_by, "manage_permissions"):
        raise HTTPException(status_code=403, detail="Permission denied: only OWNER can manage permissions")

    perm = permission_service.set_role(
        campaign_id=campaign_id,
        user_id=data.user_id,
        user_name=data.user_name,
        role=data.role,
        created_by=data.assigned_by,
    )

    return PermissionRead.model_validate(perm)


@router.get("/{campaign_id}/permissions", response_model=list[PermissionRead])
def list_permissions(campaign_id: str) -> list[PermissionRead]:
    """List all users and their roles on a campaign."""
    perms = permission_service.list_permissions(campaign_id)
    return [PermissionRead.model_validate(p) for p in perms]


@router.get("/{campaign_id}/audit", response_model=list[AuditLogEntry])
def get_audit_log(
    campaign_id: str,
    entity_type: Optional[str] = Query(None),
    entity_id: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> list[AuditLogEntry]:
    """Query audit log for a campaign with optional filters."""
    logs = permission_service.get_audit_log(
        campaign_id=campaign_id,
        entity_type=entity_type,
        entity_id=entity_id,
        user_id=user_id,
        limit=limit,
        offset=offset,
    )
    return [AuditLogEntry.model_validate(log) for log in logs]


@router.post("/{campaign_id}/audit/{audit_id}/approve")
def approve_audit_change(campaign_id: str, audit_id: str, approved_by: str = Query(...)) -> AuditLogEntry:
    """Mark an audit log entry as approved."""
    log = permission_service.approve_change(audit_id, campaign_id, approved_by)
    if not log or log.campaign_id != campaign_id:
        raise HTTPException(status_code=404, detail="Audit log entry not found")
    return AuditLogEntry.model_validate(log)


# Entity-level permissions (Phase 9.9)


@router.patch("/{campaign_id}/entities/{entity_id}/permissions", response_model=EntityPermissionRead)
def set_entity_permission(
    campaign_id: str,
    entity_id: str,
    entity_type: str = Query(...),
    data: EntityPermissionSet = ...,
    set_by: str = Query(...),
) -> EntityPermissionRead:
    """Set entity-level permission for a role. Requires OWNER/DM role."""
    caller_role = permission_service.get_role(campaign_id, set_by)
    if not caller_role or not permission_service.has_permission(campaign_id, set_by, "manage_permissions"):
        raise HTTPException(status_code=403, detail="Permission denied: only OWNER/DM can manage entity permissions")

    perm = entity_permission_service.set_entity_permission(
        campaign_id=campaign_id,
        entity_id=entity_id,
        entity_type=entity_type,
        role=data.role,
        permission=data.permission,
        created_by=set_by,
    )
    return EntityPermissionRead.model_validate(perm)


@router.get("/{campaign_id}/entities/{entity_id}/permissions", response_model=list[EntityPermissionRead])
def get_entity_permissions(campaign_id: str, entity_id: str) -> list[EntityPermissionRead]:
    """List all role permissions for an entity."""
    perms = entity_permission_service.get_entity_permissions(campaign_id, entity_id)
    return [EntityPermissionRead.model_validate(p) for p in perms]


@router.get("/{campaign_id}/access-violations", response_model=list[AccessViolationRead])
def get_access_violations(
    campaign_id: str,
    entity_type: Optional[str] = Query(None),
    entity_id: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    minutes_ago: int = Query(60, ge=1, le=1440),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> list[AccessViolationRead]:
    """Query access violations (denied access attempts) with optional filters."""
    violations = entity_permission_service.get_access_violations(
        campaign_id=campaign_id,
        entity_type=entity_type,
        entity_id=entity_id,
        user_id=user_id,
        minutes_ago=minutes_ago,
        limit=limit,
        offset=offset,
    )
    return [AccessViolationRead.model_validate(v) for v in violations]
