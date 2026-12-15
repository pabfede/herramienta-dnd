"""
Service for recording and querying operation logs.
Handles CRDT operation persistence and history queries.
"""

from datetime import datetime, UTC
from sqlalchemy.orm import Session

from app.models.operation_log import OperationLog
from app.services.crdt import VectorClock


class OperationLogService:
    """Record and query CRDT operations."""

    @staticmethod
    def record_operation(
        session: Session,
        entity_id: str,
        entity_type: str,
        op_type: str,  # "create", "update", "delete"
        field: str | None,
        old_value,
        new_value,
        user_id: str,
        version: int,
        vector_clock: dict[str, int],
    ) -> OperationLog:
        """Record an operation in the log."""
        op = OperationLog(
            entity_id=entity_id,
            entity_type=entity_type,
            op_type=op_type,
            field=field,
            old_value=old_value,
            new_value=new_value,
            user_id=user_id,
            timestamp=datetime.now(UTC),
            version=version,
            vector_clock=vector_clock,
        )
        session.add(op)
        session.commit()
        return op

    @staticmethod
    def get_entity_history(
        session: Session,
        entity_id: str,
        entity_type: str,
        from_ts: datetime | None = None,
        to_ts: datetime | None = None,
    ) -> list[OperationLog]:
        """Get operation history for an entity."""
        query = session.query(OperationLog).filter(
            OperationLog.entity_id == entity_id,
            OperationLog.entity_type == entity_type,
        )

        if from_ts:
            query = query.filter(OperationLog.timestamp >= from_ts)
        if to_ts:
            query = query.filter(OperationLog.timestamp <= to_ts)

        return query.order_by(OperationLog.timestamp.asc()).all()

    @staticmethod
    def get_operations_up_to_timestamp(
        session: Session,
        entity_type: str | None = None,
        entity_id: str | None = None,
        up_to_ts: datetime | None = None,
    ) -> list[OperationLog]:
        """Get all operations (optionally filtered) up to timestamp."""
        query = session.query(OperationLog)

        if entity_type:
            query = query.filter(OperationLog.entity_type == entity_type)
        if entity_id:
            query = query.filter(OperationLog.entity_id == entity_id)
        if up_to_ts:
            query = query.filter(OperationLog.timestamp <= up_to_ts)

        return query.order_by(
            OperationLog.entity_id,
            OperationLog.timestamp,
        ).all()

    @staticmethod
    def reconstruct_entity_at_timestamp(
        session: Session,
        entity_id: str,
        entity_type: str,
        at_ts: datetime,
    ) -> dict | None:
        """Reconstruct entity state at a specific timestamp."""
        ops = OperationLogService.get_entity_history(
            session,
            entity_id,
            entity_type,
            to_ts=at_ts,
        )

        entity = None
        for op in ops:
            if op.op_type == "create":
                entity = op.new_value.copy() if op.new_value else {}
            elif op.op_type == "update" and op.field:
                if entity is None:
                    entity = {}
                entity[op.field] = op.new_value
            elif op.op_type == "delete":
                entity = None

        return entity

    @staticmethod
    def get_concurrent_operations(
        session: Session,
        entity_id: str,
        entity_type: str,
        field: str,
    ) -> list[OperationLog]:
        """Get operations on same field that could have conflicts."""
        return session.query(OperationLog).filter(
            OperationLog.entity_id == entity_id,
            OperationLog.entity_type == entity_type,
            OperationLog.field == field,
            OperationLog.op_type == "update",
        ).order_by(OperationLog.timestamp.asc()).all()
