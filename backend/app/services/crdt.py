"""
CRDT (Conflict-free Replicated Data Type) logic with vector clocks.
Tracks causal ordering, enables deterministic conflict resolution.
"""

from typing import Optional


class VectorClock:
    """Tracks (user_id, version) for causal ordering. Immutable."""

    def __init__(self, clock: Optional[dict[str, int]] = None):
        self.clock = clock or {}

    @staticmethod
    def from_dict(data: dict) -> "VectorClock":
        return VectorClock(data.copy() if data else {})

    def to_dict(self) -> dict[str, int]:
        return self.clock.copy()

    def increment(self, user_id: str) -> "VectorClock":
        """Return new vector clock with incremented user version."""
        new_clock = self.clock.copy()
        new_clock[user_id] = new_clock.get(user_id, 0) + 1
        return VectorClock(new_clock)

    def merge(self, other: "VectorClock") -> "VectorClock":
        """Return new vector clock as component-wise max."""
        new_clock = self.clock.copy()
        for user_id, version in other.clock.items():
            new_clock[user_id] = max(new_clock.get(user_id, 0), version)
        return VectorClock(new_clock)

    def causal_order(self, other: "VectorClock") -> Optional[str]:
        """
        Determine causal relationship:
        - "before": self causally precedes other
        - "after": other causally precedes self
        - "concurrent": no causal ordering (conflict)
        - "equal": identical clocks
        """
        if self.clock == other.clock:
            return "equal"

        self_before = all(self.clock.get(u, 0) <= other.clock.get(u, 0) for u in set(self.clock) | set(other.clock))
        other_before = all(other.clock.get(u, 0) <= self.clock.get(u, 0) for u in set(self.clock) | set(other.clock))

        if self_before and not other_before:
            return "before"
        if other_before and not self_before:
            return "after"
        if self_before and other_before:
            return "equal"
        return "concurrent"

    def __repr__(self) -> str:
        return f"VectorClock({self.clock})"


class CRDTOperation:
    """Single operation tagged with vector clock for deterministic ordering."""

    def __init__(
        self,
        entity_id: str,
        entity_type: str,
        op_type: str,
        field: Optional[str],
        old_value,
        new_value,
        user_id: str,
        timestamp: int,  # milliseconds since epoch
        vector_clock: dict[str, int],
    ):
        self.entity_id = entity_id
        self.entity_type = entity_type
        self.op_type = op_type
        self.field = field
        self.old_value = old_value
        self.new_value = new_value
        self.user_id = user_id
        self.timestamp = timestamp
        self.vector_clock = VectorClock(vector_clock)

    @staticmethod
    def from_log_entry(log_entry) -> "CRDTOperation":
        """Convert OperationLog entry to CRDTOperation."""
        from app.models.operation_log import OperationLog
        return CRDTOperation(
            entity_id=log_entry.entity_id,
            entity_type=log_entry.entity_type,
            op_type=log_entry.op_type,
            field=log_entry.field,
            old_value=log_entry.old_value,
            new_value=log_entry.new_value,
            user_id=log_entry.user_id,
            timestamp=int(log_entry.timestamp.timestamp() * 1000),
            vector_clock=log_entry.vector_clock,
        )

    def to_dict(self) -> dict:
        return {
            "entity_id": self.entity_id,
            "entity_type": self.entity_type,
            "op_type": self.op_type,
            "field": self.field,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "user_id": self.user_id,
            "timestamp": self.timestamp,
            "vector_clock": self.vector_clock.to_dict(),
        }


class CRDTMergeResult:
    """Result of merging two concurrent operations."""

    def __init__(
        self,
        is_conflict: bool,
        merged_op: Optional[CRDTOperation] = None,
        reason: str = "",
    ):
        self.is_conflict = is_conflict
        self.merged_op = merged_op
        self.reason = reason


def merge_operations(op1: CRDTOperation, op2: CRDTOperation) -> CRDTMergeResult:
    """
    Merge two concurrent operations on the same field.
    Returns conflict if both modified the same field, non-conflict if independent.
    """
    # Same entity, same field → potential conflict
    if op1.entity_id == op2.entity_id and op1.field == op2.field:
        # Use vector clock to determine order, then apply timestamp as tiebreaker
        order = op1.vector_clock.causal_order(op2.vector_clock)
        if order == "concurrent":
            # True conflict: last-write-wins (tiebreak with timestamp)
            winner = op2 if op2.timestamp > op1.timestamp else (op1 if op1.timestamp > op2.timestamp else op1)
            return CRDTMergeResult(
                is_conflict=True,
                merged_op=winner,
                reason=f"Concurrent writes on same field (picked {winner.user_id}'s version)",
            )
        elif order == "before":
            # op1 causally before op2 → op2 overwrites
            return CRDTMergeResult(
                is_conflict=False,
                merged_op=op2,
                reason=f"Causal order: {op1.user_id} before {op2.user_id}",
            )
        else:  # "after" or "equal"
            return CRDTMergeResult(
                is_conflict=False,
                merged_op=op1,
                reason=f"Causal order: {op2.user_id} before {op1.user_id}",
            )

    # Different fields or entities → auto-merge
    return CRDTMergeResult(
        is_conflict=False,
        merged_op=None,  # Both operations apply independently
        reason="Non-overlapping edits (auto-merge)",
    )
