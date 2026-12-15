"""
Delta compression for entity changes.
Sends only changed fields instead of full entity, reducing payload.
"""

from typing import Any, Optional
import logging

logger = logging.getLogger(__name__)


class DeltaCompressor:
    """
    Compress/decompress entity changes to send only deltas.
    Maintains a client-side cache; server sends diffs from last known state.
    """

    @staticmethod
    def compute_delta(entity: dict, previous: Optional[dict] = None) -> dict:
        """
        Compute delta (changed fields only) between current and previous entity.
        If no previous, return full entity with all fields.
        """
        if previous is None:
            return dict(entity)

        delta = {"id": entity.get("id")}
        for key, value in entity.items():
            prev_value = previous.get(key)
            if value != prev_value:
                delta[key] = value

        return delta

    @staticmethod
    def apply_delta(base: dict, delta: dict) -> dict:
        """Apply delta changes to a base entity, reconstructing full entity."""
        result = dict(base)
        result.update(delta)
        return result

    @staticmethod
    def compress_broadcast(entity_id: str, entity: dict, previous: Optional[dict] = None) -> dict:
        """Format entity change as broadcast message with delta."""
        delta = DeltaCompressor.compute_delta(entity, previous)
        return {
            "id": entity_id,
            "delta": delta,
            "size": len(str(delta)),  # For metrics
        }

    @staticmethod
    def expand_broadcast(delta: dict, cache: dict) -> dict:
        """Expand delta using cache to reconstruct full entity."""
        entity_id = delta.get("id")
        if entity_id not in cache:
            # Cache miss: return delta as-is, client should fetch full entity
            return delta

        base = cache[entity_id]
        return DeltaCompressor.apply_delta(base, delta)
