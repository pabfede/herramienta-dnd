"""Pydantic schemas for capability models."""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class RoleCapabilityCreate(BaseModel):
    role: str
    entity_type: str
    capability: str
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


class DelegatedAccessCreate(BaseModel):
    delegate_id: str
    capability: str
    entity_type: Optional[str] = None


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


class TimeLimitedAccessCreate(BaseModel):
    user_id: str
    capability: str
    entity_type: str
    duration_hours: int
    entity_id: Optional[str] = None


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


class ConditionalAccessCreate(BaseModel):
    role: str
    entity_type: str
    capability: str
    condition_type: str
    condition_value: str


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


class EncryptedAttributeRead(BaseModel):
    attribute_name: str
    created_at: datetime
    created_by: str
    entity_type: str


class CapabilityPresetInfo(BaseModel):
    """Info about an available capability preset."""

    name: str
    description: str
    capability_count: int


class CapabilityPresetApply(BaseModel):
    """Request to apply a preset to a role."""

    preset_name: str
    role: str
    applied_by: str
