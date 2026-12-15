"""
Automatic merge strategy for non-overlapping edits.
Reduces conflict burden by merging independent changes.
"""

from typing import Optional


class AutoMergeResult:
    """Result of attempting automatic merge."""

    def __init__(
        self,
        success: bool,
        merged_entity: Optional[dict] = None,
        conflicts: Optional[list[str]] = None,
    ):
        self.success = success
        self.merged_entity = merged_entity or {}
        self.conflicts = conflicts or []


def find_edited_fields(base: dict, version: dict) -> set[str]:
    """Find all fields edited between base and version."""
    edited = set()
    for key in set(base.keys()) | set(version.keys()):
        if base.get(key) != version.get(key):
            edited.add(key)
    return edited


def auto_merge_entities(base: dict, local: dict, remote: dict) -> AutoMergeResult:
    """
    Three-way merge: apply non-overlapping edits from both local and remote.
    Returns merged entity if no conflicts, else lists conflicting fields.

    Strategy:
    1. Find fields edited by local only → include from local
    2. Find fields edited by remote only → include from remote
    3. Find fields edited by both → conflict (need user resolution)
    """
    if not base:
        base = {}

    local_edits = find_edited_fields(base, local)
    remote_edits = find_edited_fields(base, remote)

    # Fields edited by both = conflicts
    conflicts = local_edits & remote_edits

    if conflicts:
        return AutoMergeResult(
            success=False,
            conflicts=sorted(list(conflicts)),
        )

    # Merge non-overlapping edits
    merged = base.copy()

    # Apply local edits
    for field in local_edits - conflicts:
        merged[field] = local[field]

    # Apply remote edits
    for field in remote_edits - conflicts:
        merged[field] = remote[field]

    return AutoMergeResult(
        success=True,
        merged_entity=merged,
        conflicts=[],
    )
