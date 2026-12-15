"""
WebSocket router for real-time multiplayer campaign synchronization.
Clients join a campaign and receive broadcasts of changes.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, HTTPException
from pydantic import BaseModel
import uuid
import json
import logging

from app.services.multiplayer import multiplayer_manager
from app.services.conflict_resolver import ConflictResolver, EntitySnapshot, get_strategy_for_entity

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/multiplayer", tags=["multiplayer"])

# Map of active WebSocket connections: (campaign_id, client_id) -> websocket
active_connections: dict[tuple[str, str], WebSocket] = {}


@router.websocket("/ws/campaigns/{campaign_id}")
async def websocket_campaign(
    websocket: WebSocket,
    campaign_id: str,
    dm_name: str = Query(default="Anonymous"),
):
    """
    WebSocket endpoint for real-time campaign collaboration.
    Clients send/receive events and see active collaborators.
    """
    client_id = str(uuid.uuid4())

    await websocket.accept()
    logger.info(f"Client {client_id} connected to campaign {campaign_id}")

    try:
        # Join the campaign room, passing the websocket for broadcasts
        room = multiplayer_manager.join_campaign(client_id, campaign_id, dm_name, websocket)
        active_connections[(campaign_id, client_id)] = websocket

        # Send welcome with current collaborators
        await websocket.send_json({
            "type": "joined",
            "client_id": client_id,
            "campaign_id": campaign_id,
            "collaborators": room.get_collaborators_summary(),
        })

        # Notify others of new collaborator
        multiplayer_manager.broadcast_event(
            campaign_id,
            "collaborator_joined",
            {"dm_name": dm_name},
            sender_id=client_id,
        )

        # Listen for messages from client
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)

            # Handle different message types
            if data.get("type") == "event":
                # Broadcast user event (NPC update, location change, etc.)
                multiplayer_manager.broadcast_event(
                    campaign_id,
                    data.get("event_type", "unknown"),
                    data.get("data", {}),
                    sender_id=client_id,
                )
            elif data.get("type") == "ping":
                # Keep-alive ping
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        logger.info(f"Client {client_id} disconnected from campaign {campaign_id}")
        multiplayer_manager.leave_campaign(client_id)
        active_connections.pop((campaign_id, client_id), None)

        # Notify others of departure
        multiplayer_manager.broadcast_event(
            campaign_id,
            "collaborator_left",
            {"dm_name": dm_name},
            sender_id=client_id,
        )

    except Exception as e:
        logger.error(f"WebSocket error for client {client_id}: {e}")
        try:
            await websocket.close()
        except Exception:
            pass


@router.get("/campaigns/{campaign_id}/collaborators")
async def get_campaign_collaborators(campaign_id: str):
    """Get list of active collaborators in a campaign."""
    return {
        "campaign_id": campaign_id,
        "collaborators": multiplayer_manager.get_campaign_collaborators(campaign_id),
    }


class ConflictResolutionRequest(BaseModel):
    """Request to resolve a conflict between local and remote entities."""
    entity_type: str
    local_entity: dict
    remote_entity: dict
    base_entity: dict | None = None


@router.post("/conflicts/resolve")
async def resolve_conflict(request: ConflictResolutionRequest):
    """
    Resolve a conflict between local and remote entity versions.
    Returns merged entity and conflict details.
    """
    try:
        strategy = get_strategy_for_entity(request.entity_type)

        local = EntitySnapshot(
            id=request.local_entity["id"],
            name=request.local_entity["name"],
            description=request.local_entity.get("description"),
            custom_fields=request.local_entity.get("custom_fields", {}),
            version=request.local_entity["version"],
        )

        remote = EntitySnapshot(
            id=request.remote_entity["id"],
            name=request.remote_entity["name"],
            description=request.remote_entity.get("description"),
            custom_fields=request.remote_entity.get("custom_fields", {}),
            version=request.remote_entity["version"],
        )

        base = None
        if request.base_entity:
            base = EntitySnapshot(
                id=request.base_entity["id"],
                name=request.base_entity["name"],
                description=request.base_entity.get("description"),
                custom_fields=request.base_entity.get("custom_fields", {}),
                version=request.base_entity["version"],
            )

        result = ConflictResolver.resolve(local, remote, base, strategy)

        return {
            "strategy": result.strategy,
            "merged_entity": result.merged_entity,
            "has_conflict": result.has_conflict,
            "conflict_details": result.conflict_details,
        }
    except Exception as e:
        logger.error(f"Conflict resolution error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
