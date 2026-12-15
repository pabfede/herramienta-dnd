"""Real-time permission updates via WebSocket: broadcast permission changes to connected clients."""

import json
import logging
from typing import Dict, Set
from fastapi import WebSocket, WebSocketDisconnect, APIRouter
from datetime import UTC, datetime

logger = logging.getLogger(__name__)


class PermissionBroadcaster:
    """Manages WebSocket connections and broadcasts permission changes."""

    def __init__(self):
        # campaign_id -> set of connected websockets
        self.active_connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, campaign_id: str, websocket: WebSocket):
        """Register a new WebSocket connection for a campaign."""
        await websocket.accept()
        if campaign_id not in self.active_connections:
            self.active_connections[campaign_id] = set()
        self.active_connections[campaign_id].add(websocket)
        logger.info(f"WebSocket connected for campaign {campaign_id}, total: {len(self.active_connections[campaign_id])}")

    def disconnect(self, campaign_id: str, websocket: WebSocket):
        """Unregister a WebSocket connection."""
        if campaign_id in self.active_connections:
            self.active_connections[campaign_id].discard(websocket)
            if not self.active_connections[campaign_id]:
                del self.active_connections[campaign_id]
            logger.info(f"WebSocket disconnected for campaign {campaign_id}")

    async def broadcast_permission_change(
        self,
        campaign_id: str,
        change_type: str,  # "capability", "delegated", "time_limited", "conditional"
        user_id: str,
        affected_user_id: str,
        entity_type: str,
        capability: str,
        details: dict = None,
    ):
        """Broadcast a permission change to all connected clients."""
        message = {
            "type": "permission_change",
            "timestamp": datetime.now(UTC).isoformat(),
            "change_type": change_type,
            "user_id": user_id,  # Who made the change
            "affected_user_id": affected_user_id,  # Who is affected
            "entity_type": entity_type,
            "capability": capability,
            "details": details or {},
        }

        if campaign_id in self.active_connections:
            disconnected = set()
            for websocket in self.active_connections[campaign_id]:
                try:
                    await websocket.send_json(message)
                except Exception as e:
                    logger.error(f"Error sending permission update: {e}")
                    disconnected.add(websocket)

            # Clean up disconnected clients
            for ws in disconnected:
                self.disconnect(campaign_id, ws)

    async def broadcast_access_violation(
        self,
        campaign_id: str,
        user_id: str,
        entity_type: str,
        entity_id: str,
        action: str,
        reason: str,
    ):
        """Broadcast an access violation to administrators."""
        message = {
            "type": "access_violation",
            "timestamp": datetime.now(UTC).isoformat(),
            "user_id": user_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "reason": reason,
        }

        if campaign_id in self.active_connections:
            disconnected = set()
            for websocket in self.active_connections[campaign_id]:
                try:
                    await websocket.send_json(message)
                except Exception as e:
                    logger.error(f"Error sending access violation: {e}")
                    disconnected.add(websocket)

            for ws in disconnected:
                self.disconnect(campaign_id, ws)


# Global broadcaster instance
broadcaster = PermissionBroadcaster()


def get_broadcaster() -> PermissionBroadcaster:
    """Get the global permission broadcaster instance."""
    return broadcaster
