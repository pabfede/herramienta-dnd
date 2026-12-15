"""Schemas for entity-level permissions and access violations."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class EntityPermissionSet(BaseModel):
    """Request to set entity permission for a role."""

    role: str  # OWNER, DM, PLAYER, VIEWER
    permission: str  # VISIBLE, EDITABLE, OWNER_ONLY, PUBLIC


class EntityPermissionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    entity_id: str
    role: str
    permission: str
    created_at: datetime
    created_by: str


class AccessViolationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    entity_id: str
    entity_type: str
    user_id: str
    user_name: str
    action: str
    timestamp: datetime
    denied_reason: str | None = None
