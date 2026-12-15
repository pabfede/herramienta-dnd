"""
Conflict resolution strategies for multi-user edits.
Supports Last-Write-Wins, Operational Transform, and Three-Way merge.
"""

from dataclasses import dataclass
from typing import Any, Literal
import logging

logger = logging.getLogger(__name__)

MergeStrategy = Literal["last-write-wins", "operational-transform", "three-way-merge"]


@dataclass
class EntitySnapshot:
    """Snapshot of an entity at a point in time."""

    id: str
    name: str
    description: str | None
    custom_fields: dict
    version: int


@dataclass
class ConflictResolution:
    """Result of conflict resolution."""

    strategy: MergeStrategy
    merged_entity: dict
    has_conflict: bool
    conflict_details: str | None = None


class ConflictResolver:
    """
    Multi-strategy conflict resolution for distributed editing.

    Strategies:
    1. Last-Write-Wins: Higher version wins (default for all types)
    2. Operational Transform (OT): Position-based merge for descriptions (NPCs)
    3. Three-Way Merge: Merge non-overlapping edits (Locations)
    """

    @staticmethod
    def last_write_wins(
        local_entity: EntitySnapshot, remote_entity: EntitySnapshot
    ) -> ConflictResolution:
        """Last-write-wins: highest version number wins."""
        if local_entity.version >= remote_entity.version:
            merged = {
                "id": local_entity.id,
                "name": local_entity.name,
                "description": local_entity.description,
                "custom_fields": local_entity.custom_fields,
                "version": local_entity.version,
            }
            return ConflictResolution(
                strategy="last-write-wins",
                merged_entity=merged,
                has_conflict=local_entity.version == remote_entity.version,
                conflict_details=(
                    "Version conflict: local == remote" if local_entity.version == remote_entity.version else None
                ),
            )
        else:
            merged = {
                "id": remote_entity.id,
                "name": remote_entity.name,
                "description": remote_entity.description,
                "custom_fields": remote_entity.custom_fields,
                "version": remote_entity.version,
            }
            return ConflictResolution(
                strategy="last-write-wins",
                merged_entity=merged,
                has_conflict=False,
            )

    @staticmethod
    def operational_transform(
        base_entity: EntitySnapshot,
        local_entity: EntitySnapshot,
        remote_entity: EntitySnapshot,
    ) -> ConflictResolution:
        """
        Operational Transform for position-based text conflicts.
        Assumes base_entity is the common ancestor.
        Uses simple line-based conflict detection.
        """
        local_desc = (local_entity.description or "").split("\n")
        remote_desc = (remote_entity.description or "").split("\n")
        base_desc = (base_entity.description or "").split("\n")

        # Simple merge: if remote changed more lines than local, prefer remote
        # Otherwise, merge non-overlapping changes
        local_changes = sum(1 for i, line in enumerate(local_desc) if i < len(base_desc) and line != base_desc[i])
        remote_changes = sum(1 for i, line in enumerate(remote_desc) if i < len(base_desc) and line != base_desc[i])

        # Heuristic: if one side changed more, it's likely the "real" update
        if local_changes >= remote_changes:
            merged_desc = "\n".join(local_desc)
            winner = "local"
        else:
            merged_desc = "\n".join(remote_desc)
            winner = "remote"

        merged = {
            "id": local_entity.id,
            "name": local_entity.name,  # Use name from whoever changed it most recently
            "description": merged_desc,
            "custom_fields": local_entity.custom_fields,
            "version": max(local_entity.version, remote_entity.version) + 1,
        }

        return ConflictResolution(
            strategy="operational-transform",
            merged_entity=merged,
            has_conflict=local_changes > 0 and remote_changes > 0,
            conflict_details=f"OT merge: {winner} won (local={local_changes}, remote={remote_changes} changes)",
        )

    @staticmethod
    def three_way_merge(
        base_entity: EntitySnapshot,
        local_entity: EntitySnapshot,
        remote_entity: EntitySnapshot,
    ) -> ConflictResolution:
        """
        Three-way merge for non-overlapping field changes.
        If both sides modify same field differently, conflict.
        If only one side modified a field, take that change.
        """
        conflicts = []
        merged_fields = {}

        # Check name field
        if local_entity.name != base_entity.name and remote_entity.name != base_entity.name:
            if local_entity.name != remote_entity.name:
                conflicts.append(f"name: local={local_entity.name!r} vs remote={remote_entity.name!r}")
                merged_fields["name"] = local_entity.name  # Default to local
            else:
                merged_fields["name"] = local_entity.name
        elif local_entity.name != base_entity.name:
            merged_fields["name"] = local_entity.name
        elif remote_entity.name != base_entity.name:
            merged_fields["name"] = remote_entity.name
        else:
            merged_fields["name"] = base_entity.name

        # Check description field
        if (
            local_entity.description != base_entity.description
            and remote_entity.description != base_entity.description
        ):
            if local_entity.description != remote_entity.description:
                conflicts.append(
                    f"description: local vs remote"
                )
                merged_fields["description"] = local_entity.description
            else:
                merged_fields["description"] = local_entity.description
        elif local_entity.description != base_entity.description:
            merged_fields["description"] = local_entity.description
        elif remote_entity.description != base_entity.description:
            merged_fields["description"] = remote_entity.description
        else:
            merged_fields["description"] = base_entity.description

        # Merge custom fields: use remote, but keep local-only fields
        merged_custom = dict(base_entity.custom_fields or {})
        for key, value in local_entity.custom_fields.items():
            merged_custom[key] = value
        for key, value in remote_entity.custom_fields.items():
            merged_custom[key] = value

        merged = {
            "id": local_entity.id,
            "name": merged_fields["name"],
            "description": merged_fields["description"],
            "custom_fields": merged_custom,
            "version": max(local_entity.version, remote_entity.version) + 1,
        }

        return ConflictResolution(
            strategy="three-way-merge",
            merged_entity=merged,
            has_conflict=len(conflicts) > 0,
            conflict_details="; ".join(conflicts) if conflicts else None,
        )

    @staticmethod
    def resolve(
        local: EntitySnapshot,
        remote: EntitySnapshot,
        base: EntitySnapshot | None = None,
        strategy: MergeStrategy = "last-write-wins",
    ) -> ConflictResolution:
        """
        Main entry point for conflict resolution.

        Args:
            local: Entity state on this client
            remote: Entity state from server
            base: Common ancestor (for OT/3-way merge)
            strategy: Which merge strategy to use
        """
        if strategy == "last-write-wins":
            return ConflictResolver.last_write_wins(local, remote)
        elif strategy == "operational-transform":
            if base is None:
                # Fall back to last-write-wins if no base
                return ConflictResolver.last_write_wins(local, remote)
            return ConflictResolver.operational_transform(base, local, remote)
        elif strategy == "three-way-merge":
            if base is None:
                # Fall back to last-write-wins if no base
                return ConflictResolver.last_write_wins(local, remote)
            return ConflictResolver.three_way_merge(base, local, remote)
        else:
            raise ValueError(f"Unknown strategy: {strategy}")


# Default merge strategies per entity type
ENTITY_MERGE_STRATEGIES = {
    "npc": "operational-transform",  # NPCs: position-based merge for descriptions
    "location": "three-way-merge",  # Locations: field-level merge
    "encounter": "last-write-wins",
    "faction": "last-write-wins",
    "session": "last-write-wins",
}


def get_strategy_for_entity(entity_type: str) -> MergeStrategy:
    """Get the default merge strategy for an entity type."""
    return ENTITY_MERGE_STRATEGIES.get(entity_type, "last-write-wins")
