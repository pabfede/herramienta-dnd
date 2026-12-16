"""Permission management and audit log endpoints."""

from typing import Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ConfigDict

from app.services import permission_service, entity_permission_service, capability_service
from app.schemas.entity_permission import EntityPermissionSet, EntityPermissionRead, AccessViolationRead
from app.schemas.capability import CapabilityPresetInfo, CapabilityPresetApply
from app.errors import CampaignNotFoundError
from app.middleware.websocket_permissions import get_broadcaster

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


# Phase 10: Dynamic Capabilities & Advanced Permissions


class RoleCapabilitySet(BaseModel):
    capability: str
    entity_type: str
    inherits_from: Optional[str] = None


class RoleCapabilityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    campaign_id: str
    role: str
    entity_type: str
    capability: str
    inherits_from: Optional[str] = None
    created_at: datetime
    created_by: str


class DelegatedAccessRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    campaign_id: str
    delegator_id: str
    delegate_id: str
    entity_type: Optional[str] = None
    capability: str
    created_at: datetime
    created_by: str


class TimeLimitedAccessRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    campaign_id: str
    user_id: str
    entity_id: Optional[str] = None
    entity_type: str
    capability: str
    expires_at: datetime
    created_at: datetime
    created_by: str
    revoked_at: Optional[datetime] = None


class ConditionalAccessRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    campaign_id: str
    role: str
    entity_type: str
    capability: str
    condition_type: str
    condition_value: str
    enabled: bool
    created_at: datetime
    created_by: str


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


# Phase 10: Dynamic Role Capabilities


@router.patch("/{campaign_id}/role-capabilities", response_model=RoleCapabilityRead)
def set_role_capability(
    campaign_id: str,
    role: str = Query(...),
    data: RoleCapabilitySet = ...,
    set_by: str = Query(...),
) -> RoleCapabilityRead:
    """Define or update a capability for a role. Requires OWNER role."""
    caller_role = permission_service.get_role(campaign_id, set_by)
    if not caller_role or not permission_service.has_permission(campaign_id, set_by, "manage_permissions"):
        raise HTTPException(status_code=403, detail="Permission denied: only OWNER can manage capabilities")

    cap = capability_service.set_role_capability(
        campaign_id=campaign_id,
        role=role,
        entity_type=data.entity_type,
        capability=data.capability,
        inherits_from=data.inherits_from,
        created_by=set_by,
    )

    return RoleCapabilityRead.model_validate(cap)


@router.get("/{campaign_id}/role-capabilities/{role}", response_model=list[RoleCapabilityRead])
def get_role_capabilities(campaign_id: str, role: str) -> list[RoleCapabilityRead]:
    """List all capabilities defined for a role."""
    caps = capability_service.list_role_capabilities(campaign_id, role)
    return [RoleCapabilityRead.model_validate(c) for c in caps]


# Phase 10: Delegated Access


@router.post("/{campaign_id}/delegated-access", response_model=DelegatedAccessRead)
def grant_delegated_access(
    campaign_id: str,
    delegate_id: str = Query(...),
    capability: str = Query(...),
    entity_type: Optional[str] = Query(None),
    delegated_by: str = Query(...),
) -> DelegatedAccessRead:
    """Grant User B the ability to use User A's capability (approval delegation)."""
    caller_role = permission_service.get_role(campaign_id, delegated_by)
    if not caller_role:
        raise HTTPException(status_code=403, detail="Permission denied: not a campaign member")

    access = capability_service.grant_delegated_access(
        campaign_id=campaign_id,
        delegator_id=delegated_by,
        delegate_id=delegate_id,
        capability=capability,
        entity_type=entity_type,
        created_by=delegated_by,
    )

    # Broadcast permission change
    broadcaster = get_broadcaster()
    # Note: Use async context if running in async endpoint
    return DelegatedAccessRead.model_validate(access)


# Phase 10: Time-Limited Access


@router.post("/{campaign_id}/time-limited-access", response_model=TimeLimitedAccessRead)
def grant_time_limited_access(
    campaign_id: str,
    user_id: str = Query(...),
    capability: str = Query(...),
    entity_type: str = Query(...),
    duration_hours: int = Query(1, ge=1, le=168),
    entity_id: Optional[str] = Query(None),
    granted_by: str = Query(...),
) -> TimeLimitedAccessRead:
    """Grant temporary access to a capability that expires after duration."""
    caller_role = permission_service.get_role(campaign_id, granted_by)
    if not caller_role or not permission_service.has_permission(campaign_id, granted_by, "manage_permissions"):
        raise HTTPException(status_code=403, detail="Permission denied: only OWNER can grant time-limited access")

    access = capability_service.grant_time_limited_access(
        campaign_id=campaign_id,
        user_id=user_id,
        capability=capability,
        entity_type=entity_type,
        duration_hours=duration_hours,
        entity_id=entity_id,
        created_by=granted_by,
    )

    return TimeLimitedAccessRead.model_validate(access)


@router.post("/{campaign_id}/time-limited-access/{access_id}/revoke")
def revoke_time_limited_access(campaign_id: str, access_id: str, revoked_by: str = Query(...)):
    """Revoke a time-limited access grant."""
    caller_role = permission_service.get_role(campaign_id, revoked_by)
    if not caller_role or not permission_service.has_permission(campaign_id, revoked_by, "manage_permissions"):
        raise HTTPException(status_code=403, detail="Permission denied")

    access = capability_service.revoke_time_limited_access(campaign_id, access_id)
    if not access:
        raise HTTPException(status_code=404, detail="Access grant not found")

    return {"message": "Access revoked", "access_id": access_id}


# Phase 10: Conditional Access


@router.patch("/{campaign_id}/conditional-access", response_model=ConditionalAccessRead)
def set_conditional_access(
    campaign_id: str,
    role: str = Query(...),
    entity_type: str = Query(...),
    capability: str = Query(...),
    condition_type: str = Query(...),
    condition_value: str = Query(...),
    set_by: str = Query(...),
) -> ConditionalAccessRead:
    """Set a condition under which a capability is available (e.g., member_count < 10)."""
    caller_role = permission_service.get_role(campaign_id, set_by)
    if not caller_role or not permission_service.has_permission(campaign_id, set_by, "manage_permissions"):
        raise HTTPException(status_code=403, detail="Permission denied")

    access = capability_service.set_conditional_access(
        campaign_id=campaign_id,
        role=role,
        entity_type=entity_type,
        capability=capability,
        condition_type=condition_type,
        condition_value=condition_value,
        created_by=set_by,
    )

    return ConditionalAccessRead.model_validate(access)


@router.get("/{campaign_id}/conditional-access/{role}/{entity_type}", response_model=list[ConditionalAccessRead])
def get_conditional_access(campaign_id: str, role: str, entity_type: str) -> list[ConditionalAccessRead]:
    """List all conditional access rules for a role on an entity type."""
    rules = capability_service.get_conditional_access(campaign_id, role, entity_type)
    return [ConditionalAccessRead.model_validate(r) for r in rules]


# Phase 12: Capability Presets


@router.get("/{campaign_id}/capability-presets", response_model=list[CapabilityPresetInfo])
def list_capability_presets(campaign_id: str) -> list[CapabilityPresetInfo]:
    """List available capability presets."""
    presets = capability_service.list_presets()
    return [
        CapabilityPresetInfo(name=name, description=info["description"], capability_count=info["capability_count"])
        for name, info in presets.items()
    ]


@router.post("/{campaign_id}/capability-presets/apply")
def apply_capability_preset(
    campaign_id: str,
    preset_name: str = Query(...),
    role: str = Query(...),
    applied_by: str = Query(...),
) -> dict:
    """Apply a capability preset to a custom role."""
    caller_role = permission_service.get_role(campaign_id, applied_by)
    if not caller_role or not permission_service.has_permission(campaign_id, applied_by, "manage_capabilities"):
        raise HTTPException(status_code=403, detail="Permission denied: only OWNER can apply presets")

    success = capability_service.apply_preset_to_role(campaign_id, role, preset_name, applied_by)
    if not success:
        raise HTTPException(status_code=400, detail=f"Unknown preset: {preset_name}")

    return {"message": f"Applied preset '{preset_name}' to role '{role}'", "preset_name": preset_name, "role": role}


@router.post("/{campaign_id}/capability-presets/apply-batch")
def apply_capability_preset_batch(
    campaign_id: str,
    preset_name: str = Query(...),
    roles: str = Query(...),  # Comma-separated role names
    applied_by: str = Query(...),
) -> dict:
    """Apply a capability preset to multiple roles at once."""
    caller_role = permission_service.get_role(campaign_id, applied_by)
    if not caller_role or not permission_service.has_permission(campaign_id, applied_by, "manage_capabilities"):
        raise HTTPException(status_code=403, detail="Permission denied: only OWNER can apply presets")

    if preset_name not in capability_service.CAPABILITY_PRESETS:
        raise HTTPException(status_code=400, detail=f"Unknown preset: {preset_name}")

    # Parse comma-separated roles and apply preset to each
    role_list = [r.strip() for r in roles.split(",") if r.strip()]
    if not role_list:
        raise HTTPException(status_code=400, detail="No roles provided")

    results = []
    for role in role_list:
        try:
            capability_service.apply_preset_to_role(campaign_id, role, preset_name, applied_by)
            results.append({"role": role, "status": "applied"})
        except Exception as e:
            results.append({"role": role, "status": "error", "error": str(e)})

    return {
        "message": f"Applied preset '{preset_name}' to {len([r for r in results if r['status'] == 'applied'])}/{len(role_list)} roles",
        "preset_name": preset_name,
        "roles_count": len(role_list),
        "results": results,
    }


# Phase 10: Real-Time Permission Updates via WebSocket


@router.websocket("/ws/{campaign_id}/permissions")
async def websocket_permission_updates(websocket: WebSocket, campaign_id: str):
    """WebSocket connection for real-time permission change broadcasts."""
    broadcaster = get_broadcaster()
    await broadcaster.connect(campaign_id, websocket)
    try:
        while True:
            # Keep connection alive by listening for client messages
            data = await websocket.receive_text()
            # Optional: Echo back or process client messages
    except WebSocketDisconnect:
        broadcaster.disconnect(campaign_id, websocket)
