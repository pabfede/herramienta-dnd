"""
Multiplayer campaign session management.
Handles WebSocket connections, room management, and event broadcasting.
"""

from typing import Dict, Callable, Any
from dataclasses import dataclass, field
from datetime import datetime
from fastapi import WebSocket
import logging

logger = logging.getLogger(__name__)


@dataclass
class CollaboratorInfo:
    """Info about a connected collaborator."""
    client_id: str
    dm_name: str
    connected_at: datetime
    last_activity: datetime = field(default_factory=datetime.now)
    websocket: WebSocket | None = None


@dataclass
class CampaignRoom:
    """In-memory session for a campaign."""
    campaign_id: str
    collaborators: Dict[str, CollaboratorInfo] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)

    def add_collaborator(self, client_id: str, dm_name: str = "Anonymous", websocket: WebSocket | None = None) -> CollaboratorInfo:
        """Add a client to this campaign room."""
        collab = CollaboratorInfo(client_id, dm_name, datetime.now(), websocket=websocket)
        self.collaborators[client_id] = collab
        return collab

    def remove_collaborator(self, client_id: str) -> None:
        """Remove a client from this campaign room."""
        self.collaborators.pop(client_id, None)

    def is_empty(self) -> bool:
        """Check if no collaborators connected."""
        return len(self.collaborators) == 0

    def get_collaborators_summary(self) -> list[dict]:
        """Get list of connected collaborators."""
        return [
            {
                "client_id": c.client_id,
                "dm_name": c.dm_name,
                "connected_at": c.connected_at.isoformat(),
            }
            for c in self.collaborators.values()
        ]


class MultiplayerManager:
    """
    Manages WebSocket connections and event broadcasting for multiplayer campaigns.
    Uses in-memory storage; can be swapped for Redis/database later.
    """

    def __init__(self):
        self.rooms: Dict[str, CampaignRoom] = {}
        self.client_to_campaign: Dict[str, str] = {}
        self.callbacks: Dict[str, list[Callable]] = {
            "join": [],
            "leave": [],
            "event": [],
        }

    def get_or_create_room(self, campaign_id: str) -> CampaignRoom:
        """Get existing room or create new one."""
        if campaign_id not in self.rooms:
            self.rooms[campaign_id] = CampaignRoom(campaign_id)
        return self.rooms[campaign_id]

    def join_campaign(self, client_id: str, campaign_id: str, dm_name: str = "Anonymous", websocket: WebSocket | None = None) -> CampaignRoom:
        """Join a campaign room."""
        if client_id in self.client_to_campaign:
            self._leave_campaign(client_id)

        room = self.get_or_create_room(campaign_id)
        room.add_collaborator(client_id, dm_name, websocket)
        self.client_to_campaign[client_id] = campaign_id

        for callback in self.callbacks.get("join", []):
            callback(client_id, campaign_id, dm_name)

        return room

    def _leave_campaign(self, client_id: str) -> None:
        """Internal: remove client from their current campaign."""
        campaign_id = self.client_to_campaign.get(client_id)
        if not campaign_id:
            return

        room = self.rooms.get(campaign_id)
        if room:
            room.remove_collaborator(client_id)
            for callback in self.callbacks.get("leave", []):
                callback(client_id, campaign_id)
            if room.is_empty():
                del self.rooms[campaign_id]

        del self.client_to_campaign[client_id]

    def leave_campaign(self, client_id: str) -> None:
        """Leave the current campaign."""
        self._leave_campaign(client_id)

    def broadcast_event(self, campaign_id: str, event_type: str, data: Any, sender_id: str = None) -> None:
        """Broadcast an event to all clients in a campaign."""
        room = self.rooms.get(campaign_id)
        if not room:
            return

        event = {
            "type": event_type,
            "data": data,
            "sender_id": sender_id,
            "timestamp": datetime.now().isoformat(),
        }

        for callback in self.callbacks.get("event", []):
            callback(campaign_id, event, room.collaborators.keys())

    async def broadcast_sync_change(self, campaign_id: str, entity_id: str, entity_type: str, action: str, version: int | None = None) -> None:
        """Broadcast a sync change (entity creation/update/delete) to all connected clients in a campaign."""
        room = self.rooms.get(campaign_id)
        if not room:
            return

        sync_message = {
            "type": "sync_change",
            "entity_id": entity_id,
            "entity_type": entity_type,
            "action": action,
            "version": version,
            "timestamp": datetime.now().isoformat(),
        }

        # Send to all connected WebSocket clients in this campaign
        for collab in room.collaborators.values():
            if collab.websocket:
                try:
                    await collab.websocket.send_json(sync_message)
                except Exception as e:
                    logger.error(f"Failed to broadcast to client {collab.client_id}: {e}")

    def on(self, event_name: str, callback: Callable) -> None:
        """Register callback for events."""
        if event_name not in self.callbacks:
            self.callbacks[event_name] = []
        self.callbacks[event_name].append(callback)

    def get_campaign_collaborators(self, campaign_id: str) -> list[dict]:
        """Get list of collaborators in a campaign."""
        room = self.rooms.get(campaign_id)
        return room.get_collaborators_summary() if room else []


multiplayer_manager = MultiplayerManager()
