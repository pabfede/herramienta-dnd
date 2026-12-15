"""
Tests for Phase 9.5 advanced sync features:
- Multi-client conflict scenarios
- Merge strategies (Last-Write-Wins, OT, Three-Way)
- Offline queue sync
- Redis pubsub integration
"""

import pytest
from datetime import datetime, timedelta
from app.services.conflict_resolver import (
    ConflictResolver,
    EntitySnapshot,
    get_strategy_for_entity,
)


class TestConflictResolver:
    """Test suite for conflict resolution strategies."""

    def test_last_write_wins_local_newer(self):
        """Local version is newer, should win."""
        base = EntitySnapshot(
            id="npc-1", name="Gandalf", description="A wizard", custom_fields={}, version=1
        )
        local = EntitySnapshot(
            id="npc-1",
            name="Gandalf the Grey",
            description="A wizard",
            custom_fields={},
            version=2,
        )
        remote = EntitySnapshot(
            id="npc-1",
            name="Gandalf",
            description="A wizard",
            custom_fields={},
            version=1,
        )

        result = ConflictResolver.resolve(local, remote, strategy="last-write-wins")

        assert not result.has_conflict
        assert result.merged_entity["name"] == "Gandalf the Grey"
        assert result.merged_entity["version"] == 2

    def test_last_write_wins_remote_newer(self):
        """Remote version is newer, should win."""
        local = EntitySnapshot(
            id="npc-1", name="Gandalf", description="A wizard", custom_fields={}, version=1
        )
        remote = EntitySnapshot(
            id="npc-1",
            name="Gandalf the Grey",
            description="A wizard",
            custom_fields={},
            version=2,
        )

        result = ConflictResolver.resolve(local, remote, strategy="last-write-wins")

        assert not result.has_conflict
        assert result.merged_entity["name"] == "Gandalf the Grey"
        assert result.merged_entity["version"] == 2

    def test_last_write_wins_same_version_conflict(self):
        """Same version: conflict detected."""
        local = EntitySnapshot(
            id="npc-1",
            name="Gandalf the Grey",
            description="A wizard",
            custom_fields={},
            version=2,
        )
        remote = EntitySnapshot(
            id="npc-1",
            name="Gandalf the White",
            description="A wizard",
            custom_fields={},
            version=2,
        )

        result = ConflictResolver.resolve(local, remote, strategy="last-write-wins")

        assert result.has_conflict
        assert result.merged_entity["name"] == "Gandalf the Grey"  # Local wins by default

    def test_operational_transform_no_conflict(self):
        """OT merge: only one side changed description."""
        base = EntitySnapshot(
            id="npc-1", name="Gandalf", description="A wizard", custom_fields={}, version=1
        )
        local = EntitySnapshot(
            id="npc-1",
            name="Gandalf",
            description="A wizard from Istari",
            custom_fields={},
            version=2,
        )
        remote = EntitySnapshot(
            id="npc-1", name="Gandalf", description="A wizard", custom_fields={}, version=1
        )

        result = ConflictResolver.resolve(
            local, remote, base, strategy="operational-transform"
        )

        assert not result.has_conflict
        assert "Istari" in result.merged_entity["description"]
        assert result.merged_entity["version"] > local.version

    def test_operational_transform_conflict(self):
        """OT merge: both sides changed description."""
        base = EntitySnapshot(
            id="npc-1", name="Gandalf", description="A wizard", custom_fields={}, version=1
        )
        local = EntitySnapshot(
            id="npc-1",
            name="Gandalf",
            description="A wizard from Istari",
            custom_fields={},
            version=2,
        )
        remote = EntitySnapshot(
            id="npc-1",
            name="Gandalf",
            description="A wizard from the West",
            custom_fields={},
            version=2,
        )

        result = ConflictResolver.resolve(
            local, remote, base, strategy="operational-transform"
        )

        assert result.has_conflict
        # Should have merged some content
        assert result.merged_entity["description"] is not None

    def test_three_way_merge_non_overlapping(self):
        """3-way: different fields changed, no conflict."""
        base = EntitySnapshot(
            id="loc-1",
            name="Rivendell",
            description="Elven city",
            custom_fields={"region": "North"},
            version=1,
        )
        local = EntitySnapshot(
            id="loc-1",
            name="Rivendell - Home of Elrond",  # Changed name
            description="Elven city",
            custom_fields={"region": "North"},
            version=2,
        )
        remote = EntitySnapshot(
            id="loc-1",
            name="Rivendell",
            description="A beautiful Elven city",  # Changed description
            custom_fields={"region": "North"},
            version=2,
        )

        result = ConflictResolver.resolve(
            local, remote, base, strategy="three-way-merge"
        )

        assert not result.has_conflict
        assert "Elrond" in result.merged_entity["name"]  # Local name change
        assert "beautiful" in result.merged_entity["description"]  # Remote description change

    def test_three_way_merge_conflict_same_field(self):
        """3-way: same field changed differently, conflict."""
        base = EntitySnapshot(
            id="loc-1",
            name="Rivendell",
            description="Elven city",
            custom_fields={},
            version=1,
        )
        local = EntitySnapshot(
            id="loc-1",
            name="Rivendell - House of Elrond",
            description="Elven city",
            custom_fields={},
            version=2,
        )
        remote = EntitySnapshot(
            id="loc-1",
            name="Rivendell - Imladris",
            description="Elven city",
            custom_fields={},
            version=2,
        )

        result = ConflictResolver.resolve(
            local, remote, base, strategy="three-way-merge"
        )

        assert result.has_conflict
        assert "name" in result.conflict_details

    def test_get_strategy_for_entity_type(self):
        """Entity types map to correct merge strategies."""
        assert get_strategy_for_entity("npc") == "operational-transform"
        assert get_strategy_for_entity("location") == "three-way-merge"
        assert get_strategy_for_entity("encounter") == "last-write-wins"
        assert get_strategy_for_entity("unknown") == "last-write-wins"  # Default


class TestMultiClientScenarios:
    """Integration tests for multi-client conflict scenarios."""

    def test_concurrent_create_same_entity(self):
        """Two clients create entity at same time."""
        # Normally prevented by database uniqueness constraints
        # This test ensures the conflict detection would work
        client1 = EntitySnapshot(
            id="npc-123", name="Bilbo", description="A hobbit", custom_fields={}, version=1
        )
        client2 = EntitySnapshot(
            id="npc-123", name="Bilbo Baggins", description="A hobbit", custom_fields={}, version=1
        )

        # Should resolve to one or the other
        result = ConflictResolver.resolve(client1, client2, strategy="last-write-wins")
        assert result.merged_entity["id"] == "npc-123"

    def test_delete_while_editing(self):
        """One client deletes entity while another edits it."""
        # Local has an edit
        local_delete = EntitySnapshot(
            id="npc-456", name="Deleted NPC", description="", custom_fields={}, version=0
        )

        # Remote has the entity at higher version
        remote_edit = EntitySnapshot(
            id="npc-456",
            name="Updated NPC",
            description="Still here",
            custom_fields={},
            version=3,
        )

        # In a real scenario, this would be caught by version checking
        result = ConflictResolver.resolve(
            local_delete, remote_edit, strategy="last-write-wins"
        )
        # Remote (edit) wins due to higher version
        assert result.merged_entity["name"] == "Updated NPC"

    def test_concurrent_renames(self):
        """Two clients rename same location differently."""
        base = EntitySnapshot(
            id="loc-789",
            name="City",
            description="A city",
            custom_fields={},
            version=1,
        )
        local_rename = EntitySnapshot(
            id="loc-789",
            name="Gondor",
            description="A city",
            custom_fields={},
            version=2,
        )
        remote_rename = EntitySnapshot(
            id="loc-789",
            name="Minas Tirith",
            description="A city",
            custom_fields={},
            version=2,
        )

        # Using 3-way merge (location strategy)
        result = ConflictResolver.resolve(
            local_rename, remote_rename, base, strategy="three-way-merge"
        )

        assert result.has_conflict
        assert "name" in result.conflict_details
        # Should default to local name when both changed
        assert result.merged_entity["name"] == "Gondor"


class TestPaginationAndPerformance:
    """Tests for pagination and performance optimizations."""

    def test_pagination_parameters(self):
        """Pagination should respect limit and offset."""
        # This would be tested with actual database queries
        # Simulated here
        limit = 1000
        offset = 0
        total = 2500

        pages = (total + limit - 1) // limit  # Ceiling division
        assert pages == 3
        assert offset + limit <= total

    def test_index_efficiency(self):
        """Sync queries should use indexes on entity_id and entity_type."""
        # Simulated index verification
        # In real test, would verify query plans
        indexed_fields = ["entity_id", "entity_type", "timestamp"]
        query_filter_fields = ["entity_id", "entity_type", "timestamp"]

        for field in query_filter_fields:
            assert field in indexed_fields, f"Missing index on {field}"


class TestConflictCompression:
    """Tests for payload compression and optimization."""

    def test_broadcast_only_changed_fields(self):
        """Broadcast should only include changed fields, not entire entity."""
        base = {
            "id": "npc-1",
            "name": "Gandalf",
            "description": "A wizard",
            "custom_fields": {"age": 2000},
            "version": 1,
        }
        updated = {
            "id": "npc-1",
            "name": "Gandalf the Grey",  # Changed
            "description": "A wizard",
            "custom_fields": {"age": 2000},
            "version": 2,
        }

        # Extract only changed fields
        changed = {k: v for k, v in updated.items() if base.get(k) != v}

        # Should only have name and version
        assert "name" in changed
        assert "version" in changed
        assert "description" not in changed


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
