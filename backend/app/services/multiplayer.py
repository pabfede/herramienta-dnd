"""
Multiplayer campaign session management.
Handles WebSocket connections, room management, and event broadcasting.
"""

from typing import Dict, Set, Callable, Any
from dataclasses import dataclass, field
from datetime import datetime
import json
import uuid


@dataclass
class CollaboratorInfo:
    """Info about a connected collaborator."""
    client_id: str
    dm_name: str
    connected_at: datetime
    last_activity: datetime = field(default_factory=datetime.now)


@dataclass
class CampaignRoom:
    """In-memory session for a campaign."""
    campaign_id: str
    collaborators: Dict[str, CollaboratorInfo] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)

    def add_collaborator(self, client_id: str, dm_name: str = "Anonymous") -> CollaboratorInfo:
        """Add a client to this campaign room."""
        collab = CollaboratorInfo(client_id, dm_name, datetime.now())
        self.collaborators[client_id] = collab
        return collab

    def remove_collaborator(self, client_id: str) -> None:
        """Remove a client from this campaign room."""
        self.collaborators.pop(client_id, None)

    def is_empty(self) -> bool:
        """Check if no collaborators connected."""
        return len(self.collaborators) == 0

    def get_collaborators_summary(self) -> list[dict]:
        """Get list of connected collaborators (excluding self)."""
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
        self.client_to_campaign: Dict[str, str] = {}  # Maps client_id -> campaign_id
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

    def join_campaign(self, client_id: str, campaign_id: str, dm_name: str = "Anonymous") -> CampaignRoom:
        """Join a campaign room."""
        # Leave previous campaign if any
        if client_id in self.client_to_campaign:
            self._leave_campaign(client_id)

        room = self.get_or_create_room(campaign_id)
        room.add_collaborator(client_id, dm_name)
        self.client_to_campaign[client_id] = campaign_id

        # Trigger callback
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
            # Trigger callback
            for callback in self.callbacks.get("leave", []):
                callback(client_id, campaign_id)

            # Clean up empty rooms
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

        # Trigger callback for each connected client
        for callback in self.callbacks.get("event", []):
            callback(campaign_id, event, room.collaborators.keys())

    def on(self, event_name: str, callback: Callable) -> None:
        """Register callback for events."""
        if event_name not in self.callbacks:
            self.callbacks[event_name] = []
        self.callbacks[event_name].append(callback)

    def get_campaign_collaborators(self, campaign_id: str) -> list[dict]:
        """Get list of collaborators in a campaign."""
        room = self.rooms.get(campaign_id)
        return room.get_collaborators_summary() if room else []


# Global instance
multiplayer_manager = MultiplayerManager()
