from datetime import UTC, datetime
from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class SyncLog(Base):
    """Track all mutations with user attribution. Used for sync, activity logs, and incremental backups."""

    __tablename__ = "sync_log"

    # Composite primary key: (entity_id, entity_type, timestamp)
    entity_id: Mapped[str] = mapped_column(String, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String, primary_key=True)  # 'npc', 'location', etc
    action: Mapped[str] = mapped_column(String, nullable=False)  # 'create', 'update', 'delete'
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), primary_key=True, default=lambda: datetime.now(UTC)
    )
    user_id: Mapped[str] = mapped_column(String, nullable=True)  # User who made the change
    user_name: Mapped[str] = mapped_column(String, nullable=True)  # User's display name
