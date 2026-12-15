"""
Multiplayer campaign session management.
Handles WebSocket connections, room management, presence, and event broadcasting.
"""

from typing import Dict, Callable, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, UTC
from fastapi import WebSocket
import logging

logger = logging.getLogger(__name__)


@dataclass
class CollaboratorInfo:
    """Info about a connected collaborator."""
    client_id: str
    user_id: str
    user_name: str
    connected_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_activity: datetime = field(default_factory=lambda: datetime.now(UTC))
    color: str = "#3B82F6"  # Avatar color
    websocket: WebSocket | None = None
    subscribed_entity_types: set[str] = field(default_factory=lambda: {"npc", "location", "encounter", "faction", "session"})


@dataclass
class CampaignRoom:
    """In-memory session for a campaign."""
    campaign_id: str
    collaborators: Dict[str, CollaboratorInfo] = field(default_factory=dict)
    unresolved_conflicts: Dict[str, dict] = field(default_factory=dict)  # {entity_id: {user_id, remote_entity, local_entity}}
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def add_collaborator(
        self,
        client_id: str,
        user_id: str,
        user_name: str,
        color: str = "#3B82F6",
        websocket: WebSocket | None = None,
    ) -> CollaboratorInfo:
        """Add a client to this campaign room."""
        collab = CollaboratorInfo(client_id, user_id, user_name, color=color, websocket=websocket)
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
                "user_id": c.user_id,
                "user_name": c.user_name,
                "color": c.color,
                "connected_at": c.connected_at.isoformat(),
                "last_activity": c.last_activity.isoformat(),
            }
            for c in self.collaborators.values()
        ]

    def get_presence_summary(self) -> list[dict]:
        """Get presence info (excluding inactive users)."""
        now = datetime.now(UTC)
        return [
            {
                "user_id": c.user_id,
                "user_name": c.user_name,
                "color": c.color,
                "is_idle": (now - c.last_activity).total_seconds() > 300,
            }
            for c in self.collaborators.values()
        ]


class MultiplayerManager:
    """
    Manages WebSocket connections and event broadcasting for multiplayer campaigns.
    Tracks presence, activity, conflicts, and subscriptions.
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

    def join_campaign(
        self,
        client_id: str,
        campaign_id: str,
        user_id: str,
        user_name: str,
        color: str = "#3B82F6",
        websocket: WebSocket | None = None,
    ) -> CampaignRoom:
        """Join a campaign room."""
        if client_id in self.client_to_campaign:
            self._leave_campaign(client_id)

        room = self.get_or_create_room(campaign_id)
        room.add_collaborator(client_id, user_id, user_name, color, websocket)
        self.client_to_campaign[client_id] = campaign_id

        for callback in self.callbacks.get("join", []):
            callback(client_id, campaign_id, user_id, user_name)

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

    def set_subscription(self, client_id: str, entity_types: list[str]) -> None:
        """Set which entity types a client subscribes to."""
        campaign_id = self.client_to_campaign.get(client_id)
        if not campaign_id:
            return

        room = self.rooms.get(campaign_id)
        if room and client_id in room.collaborators:
            room.collaborators[client_id].subscribed_entity_types = set(entity_types)

    def get_subscription(self, client_id: str) -> set[str]:
        """Get subscribed entity types for a client."""
        campaign_id = self.client_to_campaign.get(client_id)
        if not campaign_id:
            return set()

        room = self.rooms.get(campaign_id)
        if room and client_id in room.collaborators:
            return room.collaborators[client_id].subscribed_entity_types
        return set()

    def update_activity(self, client_id: str) -> None:
        """Update last activity time for a client."""
        campaign_id = self.client_to_campaign.get(client_id)
        if not campaign_id:
            return

        room = self.rooms.get(campaign_id)
        if room and client_id in room.collaborators:
            room.collaborators[client_id].last_activity = datetime.now(UTC)

    def record_conflict(self, campaign_id: str, entity_id: str, user_id: str, remote_entity: dict, local_entity: dict) -> None:
        """Record an unresolved conflict for an entity."""
        room = self.rooms.get(campaign_id)
        if room:
            room.unresolved_conflicts[entity_id] = {
                "user_id": user_id,
                "remote_entity": remote_entity,
                "local_entity": local_entity,
            }

    def resolve_conflict(self, campaign_id: str, entity_id: str) -> None:
        """Mark a conflict as resolved."""
        room = self.rooms.get(campaign_id)
        if room:
            room.unresolved_conflicts.pop(entity_id, None)

    def get_conflicts(self, campaign_id: str) -> list[dict]:
        """Get all unresolved conflicts in a campaign."""
        room = self.rooms.get(campaign_id)
        if not room:
            return []
        return [
            {"entity_id": eid, **conflict}
            for eid, conflict in room.unresolved_conflicts.items()
        ]

    def broadcast_event(
        self,
        campaign_id: str,
        event_type: str,
        data: Any,
        sender_id: str = None,
        entity_type: Optional[str] = None,
    ) -> None:
        """Broadcast an event to subscribed clients in a campaign."""
        room = self.rooms.get(campaign_id)
        if not room:
            return

        event = {
            "type": event_type,
            "data": data,
            "sender_id": sender_id,
            "timestamp": datetime.now(UTC).isoformat(),
        }

        for callback in self.callbacks.get("event", []):
            callback(campaign_id, event, room.collaborators.keys())

    async def broadcast_sync_change(
        self,
        campaign_id: str,
        entity_id: str,
        entity_type: str,
        action: str,
        version: int | None = None,
        user_name: Optional[str] = None,
        delta: Optional[dict] = None,
    ) -> None:
        """Broadcast a sync change to subscribed clients."""
        room = self.rooms.get(campaign_id)
        if not room:
            return

        sync_message = {
            "type": "sync_change",
            "entity_id": entity_id,
            "entity_type": entity_type,
            "action": action,
            "version": version,
            "timestamp": datetime.now(UTC).isoformat(),
            "user_name": user_name,
            "delta": delta,
        }

        # Send to subscribed clients only
        for collab in room.collaborators.values():
            if collab.websocket and entity_type in collab.subscribed_entity_types:
                try:
                    await collab.websocket.send_json(sync_message)
                except Exception as e:
                    logger.error(f"Failed to broadcast to client {collab.client_id}: {e}")

    async def broadcast_presence(self, campaign_id: str) -> None:
        """Broadcast presence update to all clients in a campaign."""
        room = self.rooms.get(campaign_id)
        if not room:
            return

        presence_message = {
            "type": "presence_update",
            "users": room.get_presence_summary(),
            "timestamp": datetime.now(UTC).isoformat(),
        }

        for collab in room.collaborators.values():
            if collab.websocket:
                try:
                    await collab.websocket.send_json(presence_message)
                except Exception as e:
                    logger.error(f"Failed to send presence to {collab.client_id}: {e}")

    def on(self, event_name: str, callback: Callable) -> None:
        """Register callback for events."""
        if event_name not in self.callbacks:
            self.callbacks[event_name] = []
        self.callbacks[event_name].append(callback)

    def get_campaign_collaborators(self, campaign_id: str) -> list[dict]:
        """Get list of collaborators in a campaign."""
        room = self.rooms.get(campaign_id)
        return room.get_collaborators_summary() if room else []

    def get_campaign_presence(self, campaign_id: str) -> list[dict]:
        """Get presence info for a campaign."""
        room = self.rooms.get(campaign_id)
        return room.get_presence_summary() if room else []


multiplayer_manager = MultiplayerManager()
