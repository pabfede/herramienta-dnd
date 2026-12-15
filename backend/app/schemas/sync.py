from datetime import datetime

from pydantic import BaseModel

from app.schemas._util import camel_model_config


class SyncEntityChange(BaseModel):
    model_config = camel_model_config

    id: str
    name: str | None = None
    version: int | None = None
    updated_at: datetime | None = None
    action: str  # 'create', 'update', 'delete'


class SyncResponse(BaseModel):
    model_config = camel_model_config

    npc: list[SyncEntityChange] = []
    location: list[SyncEntityChange] = []
    faction: list[SyncEntityChange] = []
    encounter: list[SyncEntityChange] = []
    session: list[SyncEntityChange] = []
    last_synced: datetime


class IncrementalBackupResponse(BaseModel):
    model_config = camel_model_config

    entities: dict[str, list[dict]]
    timestamp: datetime
