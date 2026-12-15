from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models.campaign import Campaign
from app.models.encounter import Encounter
from app.models.faction import Faction
from app.models.location import Location
from app.models.npc import Npc
from app.models.session import Session as SessionModel
from app.models.sync import SyncLog


# Map entity_type strings to model classes
ENTITY_TYPE_MAP = {
    "npc": Npc,
    "location": Location,
    "faction": Faction,
    "encounter": Encounter,
    "session": SessionModel,
}


def log_change(
    session: Session, entity_id: str, entity_type: str, action: str, timestamp: datetime | None = None
) -> None:
    """Log a change to SyncLog. Called by repository when entities are mutated."""
    sync_entry = SyncLog(
        entity_id=entity_id,
        entity_type=entity_type,
        action=action,
        timestamp=timestamp,
    )
    session.add(sync_entry)


def get_changed_entities(
    session: Session, since: datetime, limit: int = 1000, offset: int = 0
) -> tuple[dict[str, list[dict]], int]:
    """
    Return entities that changed since a timestamp (paginated).
    Result: ({entity_type: [{id, name, version, updated_at, action}, ...]}, total_count)
    Last-write-wins: if entity appears multiple times, only return the latest.
    """
    # Get all sync log entries since timestamp (sorted by timestamp)
    logs = (
        session.query(SyncLog)
        .filter(SyncLog.timestamp > since)
        .order_by(SyncLog.timestamp.desc())
        .all()
    )

    # Group by (entity_id, entity_type), keep only the latest action
    latest_changes: dict[tuple[str, str], SyncLog] = {}
    for log in logs:
        key = (log.entity_id, log.entity_type)
        if key not in latest_changes or log.timestamp > latest_changes[key].timestamp:
            latest_changes[key] = log

    total_count = len(latest_changes)

    # Apply pagination to the latest changes
    changes_list = list(latest_changes.items())
    paginated_changes = changes_list[offset : offset + limit]

    # Fetch entities that weren't deleted
    result: dict[str, list] = {}
    for (entity_id, entity_type), log in paginated_changes:
        if log.action == "delete":
            # For deletes, just add a marker; full entity data not needed
            if entity_type not in result:
                result[entity_type] = []
            result[entity_type].append(
                {"id": entity_id, "action": "delete", "timestamp": log.timestamp}
            )
        else:
            # Fetch the entity
            model_class = ENTITY_TYPE_MAP.get(entity_type)
            if not model_class:
                continue
            entity = session.query(model_class).filter_by(id=entity_id).first()
            if entity:
                if entity_type not in result:
                    result[entity_type] = []
                result[entity_type].append(
                    {
                        "id": entity.id,
                        "name": entity.name,
                        "version": entity.version,
                        "updated_at": entity.updated_at,
                        "action": log.action,
                    }
                )

    return result, total_count


def prune_sync_log(session: Session, before: datetime, keep_days: int = 30) -> int:
    """Delete old sync log entries. Called periodically to avoid unbounded growth."""
    cutoff = before - timedelta(days=keep_days)
    deleted = session.query(SyncLog).filter(SyncLog.timestamp < cutoff).delete()
    session.commit()
    return deleted
