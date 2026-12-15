"""
Tests for CRDT, vector clocks, auto-merge, and operation history.
"""

import pytest
from app.services.crdt import VectorClock, CRDTOperation, merge_operations
from app.services.auto_merge import auto_merge_entities


class TestVectorClock:
    """Test vector clock causal ordering."""

    def test_increment(self):
        """Increment vector clock for a user."""
        vc = VectorClock()
        vc1 = vc.increment("alice")
        assert vc1.to_dict() == {"alice": 1}

        vc2 = vc1.increment("alice")
        assert vc2.to_dict() == {"alice": 2}

        vc3 = vc2.increment("bob")
        assert vc3.to_dict() == {"alice": 2, "bob": 1}

    def test_merge_clocks(self):
        """Merge two vector clocks (component-wise max)."""
        vc1 = VectorClock({"alice": 2, "bob": 1})
        vc2 = VectorClock({"alice": 1, "bob": 3})
        merged = vc1.merge(vc2)
        assert merged.to_dict() == {"alice": 2, "bob": 3}

    def test_causal_order_before(self):
        """Detect when one clock causally precedes another."""
        vc1 = VectorClock({"alice": 1})
        vc2 = VectorClock({"alice": 2})
        assert vc1.causal_order(vc2) == "before"
        assert vc2.causal_order(vc1) == "after"

    def test_causal_order_concurrent(self):
        """Detect concurrent updates (no causal order)."""
        vc1 = VectorClock({"alice": 1})
        vc2 = VectorClock({"bob": 1})
        assert vc1.causal_order(vc2) == "concurrent"
        assert vc2.causal_order(vc1) == "concurrent"

    def test_causal_order_equal(self):
        """Detect identical clocks."""
        vc1 = VectorClock({"alice": 1, "bob": 2})
        vc2 = VectorClock({"alice": 1, "bob": 2})
        assert vc1.causal_order(vc2) == "equal"


class TestCRDTMerge:
    """Test merging concurrent CRDT operations."""

    def test_merge_different_fields_no_conflict(self):
        """Non-overlapping edits should auto-merge."""
        op1 = CRDTOperation(
            entity_id="npc1",
            entity_type="npc",
            op_type="update",
            field="name",
            old_value="Old Name",
            new_value="Alice",
            user_id="alice",
            timestamp=1000,
            vector_clock={"alice": 1},
        )

        op2 = CRDTOperation(
            entity_id="npc1",
            entity_type="npc",
            op_type="update",
            field="description",
            old_value="Old Desc",
            new_value="Wizard",
            user_id="bob",
            timestamp=1001,
            vector_clock={"bob": 1},
        )

        result = merge_operations(op1, op2)
        assert not result.is_conflict
        assert result.reason == "Non-overlapping edits (auto-merge)"

    def test_merge_concurrent_same_field_conflict(self):
        """Concurrent edits to same field = conflict, resolved by timestamp."""
        op1 = CRDTOperation(
            entity_id="npc1",
            entity_type="npc",
            op_type="update",
            field="name",
            old_value="Name",
            new_value="Alice",
            user_id="alice",
            timestamp=1000,
            vector_clock={"alice": 1},
        )

        op2 = CRDTOperation(
            entity_id="npc1",
            entity_type="npc",
            op_type="update",
            field="name",
            old_value="Name",
            new_value="Alicia",
            user_id="bob",
            timestamp=1001,  # Later timestamp wins
            vector_clock={"bob": 1},
        )

        result = merge_operations(op1, op2)
        assert result.is_conflict
        assert result.merged_op.user_id == "bob"  # Later timestamp wins

    def test_merge_causal_order_no_conflict(self):
        """Operations with causal order don't conflict."""
        op1 = CRDTOperation(
            entity_id="npc1",
            entity_type="npc",
            op_type="update",
            field="name",
            old_value="Old",
            new_value="New1",
            user_id="alice",
            timestamp=1000,
            vector_clock={"alice": 1},
        )

        op2 = CRDTOperation(
            entity_id="npc1",
            entity_type="npc",
            op_type="update",
            field="name",
            old_value="New1",
            new_value="New2",
            user_id="bob",
            timestamp=1001,
            vector_clock={"alice": 1, "bob": 1},  # Bob's clock includes Alice's
        )

        result = merge_operations(op1, op2)
        assert not result.is_conflict
        assert result.merged_op == op2


class TestAutoMerge:
    """Test automatic merge of non-overlapping edits."""

    def test_auto_merge_success(self):
        """Merge non-overlapping edits."""
        base = {"name": "NPC", "description": "Description"}
        local = {"name": "Alice", "description": "Description"}  # Only name changed
        remote = {"name": "NPC", "description": "Wizard"}  # Only description changed

        result = auto_merge_entities(base, local, remote)
        assert result.success
        assert result.merged_entity == {"name": "Alice", "description": "Wizard"}
        assert result.conflicts == []

    def test_auto_merge_conflict(self):
        """Detect conflict when both edit same field."""
        base = {"name": "NPC"}
        local = {"name": "Alice"}
        remote = {"name": "Bob"}

        result = auto_merge_entities(base, local, remote)
        assert not result.success
        assert result.conflicts == ["name"]

    def test_auto_merge_multiple_fields(self):
        """Complex merge with multiple fields."""
        base = {
            "name": "NPC",
            "description": "Description",
            "level": 1,
            "race": "Human",
        }
        local = {
            "name": "Alice",  # Changed
            "description": "Description",
            "level": 2,  # Changed
            "race": "Human",
        }
        remote = {
            "name": "NPC",
            "description": "Wizard",  # Changed
            "level": 1,
            "race": "Elf",  # Changed
        }

        result = auto_merge_entities(base, local, remote)
        assert result.success
        assert result.merged_entity == {
            "name": "Alice",
            "description": "Wizard",
            "level": 2,
            "race": "Elf",
        }

    def test_auto_merge_multiple_conflicts(self):
        """Multiple conflicting fields."""
        base = {"name": "NPC", "level": 1}
        local = {"name": "Alice", "level": 2}
        remote = {"name": "Bob", "level": 3}

        result = auto_merge_entities(base, local, remote)
        assert not result.success
        assert set(result.conflicts) == {"name", "level"}


class TestOperationReconstruction:
    """Test reconstructing entity state from operations."""

    def test_reconstruct_from_operations(self):
        """Replay operations to reconstruct state."""
        ops = [
            CRDTOperation(
                entity_id="npc1",
                entity_type="npc",
                op_type="create",
                field=None,
                old_value=None,
                new_value={"id": "npc1", "name": "Alice", "level": 1},
                user_id="alice",
                timestamp=1000,
                vector_clock={"alice": 1},
            ),
            CRDTOperation(
                entity_id="npc1",
                entity_type="npc",
                op_type="update",
                field="level",
                old_value=1,
                new_value=2,
                user_id="alice",
                timestamp=1001,
                vector_clock={"alice": 2},
            ),
            CRDTOperation(
                entity_id="npc1",
                entity_type="npc",
                op_type="update",
                field="description",
                old_value=None,
                new_value="Powerful wizard",
                user_id="bob",
                timestamp=1002,
                vector_clock={"alice": 2, "bob": 1},
            ),
        ]

        # Reconstruct state at each point
        state = {}
        for op in ops:
            if op.op_type == "create":
                state = op.new_value.copy()
            elif op.op_type == "update":
                state[op.field] = op.new_value

        assert state == {"id": "npc1", "name": "Alice", "level": 2, "description": "Powerful wizard"}

    def test_reconstruct_at_timestamp(self):
        """Reconstruct state as it was at specific timestamp."""
        ops = [
            CRDTOperation(
                entity_id="npc1",
                entity_type="npc",
                op_type="create",
                field=None,
                old_value=None,
                new_value={"id": "npc1", "name": "Alice"},
                user_id="alice",
                timestamp=1000,
                vector_clock={"alice": 1},
            ),
            CRDTOperation(
                entity_id="npc1",
                entity_type="npc",
                op_type="update",
                field="level",
                old_value=None,
                new_value=5,
                user_id="alice",
                timestamp=2000,
                vector_clock={"alice": 2},
            ),
        ]

        # State at timestamp 1500 (before level update)
        state_at_1500 = {}
        for op in ops:
            if op.timestamp <= 1500:
                if op.op_type == "create":
                    state_at_1500 = op.new_value.copy()
                elif op.op_type == "update":
                    state_at_1500[op.field] = op.new_value

        assert state_at_1500 == {"id": "npc1", "name": "Alice"}

        # State at timestamp 2500 (after level update)
        state_at_2500 = {}
        for op in ops:
            if op.timestamp <= 2500:
                if op.op_type == "create":
                    state_at_2500 = op.new_value.copy()
                elif op.op_type == "update":
                    state_at_2500[op.field] = op.new_value

        assert state_at_2500 == {"id": "npc1", "name": "Alice", "level": 5}
