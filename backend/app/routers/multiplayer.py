"""
WebSocket router for real-time multiplayer campaign synchronization.
Clients join a campaign and receive broadcasts of changes.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
import uuid
import json
import logging

from app.services.multiplayer import multiplayer_manager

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
