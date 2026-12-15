"""
Immutable operation log for CRDT and time-travel debugging.
Each operation records: entity_id, entity_type, op_type, field, old/new values, user_id, timestamp, vector_clock.
"""

import uuid
from datetime import UTC, datetime
from typing import Optional

from sqlalchemy import JSON, DateTime, Integer, String, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class OperationLog(Base):
    """Immutable append-only log of all entity changes."""

    __tablename__ = "operation_log"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    entity_id: Mapped[str] = mapped_column(String, nullable=False)
    entity_type: Mapped[str] = mapped_column(String, nullable=False)  # e.g., "npc", "location"
    op_type: Mapped[str] = mapped_column(String, nullable=False)  # "create", "update", "delete"
    field: Mapped[Optional[str]] = mapped_column(String, nullable=True)  # None for create/delete
    old_value: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    new_value: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    user_id: Mapped[str] = mapped_column(String, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    version: Mapped[int] = mapped_column(Integer, nullable=False)  # Entity version after operation
    vector_clock: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)  # {user_id: version}

    __table_args__ = (
        Index("ix_operation_log_entity_timestamp", "entity_id", "timestamp"),
        Index("ix_operation_log_entity_type", "entity_type"),
    )
