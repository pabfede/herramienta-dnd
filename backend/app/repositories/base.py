from datetime import UTC, datetime
from typing import Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

ModelT = TypeVar("ModelT")


def _get_entity_type(model) -> str:
    """Extract entity type from model class name."""
    name = model.__name__.lower()
    return name


class BaseRepository(Generic[ModelT]):
    def __init__(self, session: Session, model: type[ModelT]):
        self.session = session
        self.model = model

    def list(self) -> list[ModelT]:
        return list(self.session.scalars(select(self.model)))

    def get(self, entity_id: str) -> ModelT | None:
        return self.session.get(self.model, entity_id)

    def add(self, entity: ModelT) -> ModelT:
        self.session.add(entity)
        self.session.commit()
        self.session.refresh(entity)
        # Log creation
        self._log_change(entity, "create")
        return entity

    def update(self, entity: ModelT, changes: dict) -> ModelT:
        for key, value in changes.items():
            setattr(entity, key, value)
        # Bump version on update
        if hasattr(entity, "version"):
            entity.version = (entity.version or 0) + 1
        self.session.commit()
        self.session.refresh(entity)
        # Log update
        self._log_change(entity, "update")
        return entity

    def delete(self, entity: ModelT) -> None:
        entity_id = entity.id
        entity_type = _get_entity_type(self.model)
        self.session.delete(entity)
        self.session.commit()
        # Log delete
        self._log_delete(entity_id, entity_type)

    def _log_change(self, entity: ModelT, action: str) -> None:
        """Log entity change to SyncLog."""
        # Import here to avoid circular imports
        from app.models.sync import SyncLog

        entity_id = entity.id
        entity_type = _get_entity_type(self.model)
        sync_entry = SyncLog(
            entity_id=entity_id,
            entity_type=entity_type,
            action=action,
            timestamp=datetime.now(UTC),
        )
        self.session.add(sync_entry)
        self.session.commit()

    def _log_delete(self, entity_id: str, entity_type: str) -> None:
        """Log entity deletion to SyncLog."""
        from app.models.sync import SyncLog

        sync_entry = SyncLog(
            entity_id=entity_id,
            entity_type=entity_type,
            action="delete",
            timestamp=datetime.now(UTC),
        )
        self.session.add(sync_entry)
        self.session.commit()
