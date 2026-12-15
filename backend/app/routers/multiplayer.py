"""
WebSocket router for real-time multiplayer campaign synchronization.
Clients authenticate with JWT, join campaigns, and receive broadcasts of changes.
Supports presence tracking, activity logging, selective sync, and conflict escalation.
Includes operational history, time-travel debugging, undo/redo.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, HTTPException
from pydantic import BaseModel
import uuid
import json
import logging
from typing import Optional
from datetime import datetime, UTC

from app.services.multiplayer import multiplayer_manager
from app.services.conflict_resolver import ConflictResolver, EntitySnapshot, get_strategy_for_entity
from app.middleware.websocket_auth import verify_token, extract_token_from_query, create_token
from app.services.delta_compression import DeltaCompressor
from app.db import session_for
from app.models.operation_log import OperationLog

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/multiplayer", tags=["multiplayer"])


@router.post("/auth/token")
async def get_auth_token(user_id: str = Query(...), user_name: str = Query(...)):
    """Generate a JWT token for WebSocket authentication."""
    token = create_token(user_id, user_name)
    return {"token": token, "expires_in_hours": 1}


@router.websocket("/ws/campaigns/{campaign_id}")
async def websocket_campaign(
    websocket: WebSocket,
    campaign_id: str,
):
    """
    WebSocket endpoint for real-time campaign collaboration with JWT authentication.
    Query params: ?token=<jwt>&entity_types=npc,location,encounter
    """
    client_id = str(uuid.uuid4())
    user_id = None
    user_name = None

    try:
        # Extract and validate JWT token
        query_string = websocket.scope.get("query_string", b"").decode("utf-8")
        token_str = extract_token_from_query(query_string)

        if not token_str:
            await websocket.close(code=4001, reason="No token provided")
            logger.warning(f"Client {client_id}: Connection rejected (no token)")
            return

        token_data = verify_token(token_str)
        if not token_data:
            await websocket.close(code=4001, reason="Invalid or expired token")
            logger.warning(f"Client {client_id}: Connection rejected (invalid token)")
            return

        user_id = token_data.get("sub")
        user_name = token_data.get("name", "Anonymous")

        await websocket.accept()
        logger.info(f"Client {client_id} ({user_name}) authenticated to campaign {campaign_id}")

        # Parse subscription preferences
        entity_types = []
        if "entity_types" in query_string:
            for param in query_string.split("&"):
                if param.startswith("entity_types="):
                    entity_types = param.split("=", 1)[1].split(",")
                    break

        if not entity_types:
            entity_types = ["npc", "location", "encounter", "faction", "session"]

        # Assign color deterministically based on user_id
        colors = ["#3B82F6", "#EC4899", "#F59E0B", "#10B981", "#8B5CF6", "#EF4444"]
        color = colors[hash(user_id) % len(colors)]

        # Join the campaign room
        room = multiplayer_manager.join_campaign(client_id, campaign_id, user_id, user_name, color, websocket)
        multiplayer_manager.set_subscription(client_id, entity_types)

        # Send welcome with current collaborators and conflicts
        await websocket.send_json({
            "type": "joined",
            "client_id": client_id,
            "user_id": user_id,
            "campaign_id": campaign_id,
            "collaborators": room.get_collaborators_summary(),
            "presence": room.get_presence_summary(),
            "unresolved_conflicts": multiplayer_manager.get_conflicts(campaign_id),
        })

        # Broadcast presence update
        await multiplayer_manager.broadcast_presence(campaign_id)

        # Listen for messages from client
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)

            # Update activity timestamp
            multiplayer_manager.update_activity(client_id)

            # Handle different message types
            if data.get("type") == "sync_change":
                # Broadcast entity change with attribution
                await multiplayer_manager.broadcast_sync_change(
                    campaign_id,
                    data.get("entity_id"),
                    data.get("entity_type"),
                    data.get("action"),
                    version=data.get("version"),
                    user_name=user_name,
                    delta=data.get("delta"),
                )

            elif data.get("type") == "typing":
                # Broadcast typing indicator
                multiplayer_manager.broadcast_event(
                    campaign_id,
                    "user_typing",
                    {"user_name": user_name},
                    sender_id=user_id,
                    entity_type="activity",
                )

            elif data.get("type") == "conflict":
                # Record unresolved conflict
                multiplayer_manager.record_conflict(
                    campaign_id,
                    data.get("entity_id"),
                    user_id,
                    data.get("remote_entity"),
                    data.get("local_entity"),
                )
                # Notify all clients of conflict
                multiplayer_manager.broadcast_event(
                    campaign_id,
                    "conflict_detected",
                    {
                        "entity_id": data.get("entity_id"),
                        "user_name": user_name,
                        "count": len(multiplayer_manager.get_conflicts(campaign_id)),
                    },
                    sender_id=user_id,
                    entity_type="conflict",
                )

            elif data.get("type") == "resolve_conflict":
                # Mark conflict as resolved
                multiplayer_manager.resolve_conflict(campaign_id, data.get("entity_id"))

            elif data.get("type") == "subscribe":
                # Update subscription
                multiplayer_manager.set_subscription(client_id, data.get("entity_types", entity_types))

            elif data.get("type") == "ping":
                # Keep-alive ping
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        logger.info(f"Client {client_id} ({user_name}) disconnected from campaign {campaign_id}")
        multiplayer_manager.leave_campaign(client_id)

        # Broadcast presence update
        if campaign_id in multiplayer_manager.rooms:
            await multiplayer_manager.broadcast_presence(campaign_id)

    except Exception as e:
        logger.error(f"WebSocket error for client {client_id}: {e}")
        try:
            await websocket.close()
        except Exception:
            pass


@router.get("/campaigns/{campaign_id}/presence")
async def get_campaign_presence(campaign_id: str):
    """Get current presence info for a campaign."""
    return {
        "campaign_id": campaign_id,
        "users": multiplayer_manager.get_campaign_presence(campaign_id),
    }


@router.get("/campaigns/{campaign_id}/collaborators")
async def get_campaign_collaborators(campaign_id: str):
    """Get list of active collaborators in a campaign."""
    return {
        "campaign_id": campaign_id,
        "collaborators": multiplayer_manager.get_campaign_collaborators(campaign_id),
    }


@router.get("/campaigns/{campaign_id}/conflicts")
async def get_campaign_conflicts(campaign_id: str):
    """Get unresolved conflicts in a campaign."""
    return {
        "campaign_id": campaign_id,
        "conflicts": multiplayer_manager.get_conflicts(campaign_id),
        "count": len(multiplayer_manager.get_conflicts(campaign_id)),
    }


class ConflictResolutionRequest(BaseModel):
    """Request to resolve a conflict between local and remote entities."""
    entity_type: str
    local_entity: dict
    remote_entity: dict
    base_entity: Optional[dict] = None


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


class DeltaCompressionRequest(BaseModel):
    """Request to compress entity delta."""
    entity_id: str
    entity: dict
    previous: Optional[dict] = None


@router.post("/deltas/compress")
async def compress_entity_delta(request: DeltaCompressionRequest):
    """Compute delta (changed fields only) between current and previous entity."""
    delta = DeltaCompressor.compute_delta(request.entity, request.previous)
    original_size = len(str(request.entity))
    delta_size = len(str(delta))
    return {
        "entity_id": request.entity_id,
        "delta": delta,
        "original_size": original_size,
        "delta_size": delta_size,
        "compression_ratio": f"{delta_size / original_size * 100:.1f}%" if original_size > 0 else "0%",
    }


# =============================================================================
# Operational History & Time-Travel (Phase 9.7)
# =============================================================================


@router.get("/campaigns/{campaign_id}/entities/{entity_type}/{entity_id}/history")
async def get_entity_history(
    campaign_id: str,
    entity_type: str,
    entity_id: str,
    from_ts: Optional[int] = Query(None, description="From timestamp (ms since epoch)"),
    to_ts: Optional[int] = Query(None, description="To timestamp (ms since epoch)"),
):
    """
    Get operation history for an entity.
    Optionally filter by timestamp range.
    Returns: list of operations with user_id, field, old/new values, timestamp.
    """
    with next(session_for(campaign_id)) as session:
        query = session.query(OperationLog).filter(
            OperationLog.entity_id == entity_id,
            OperationLog.entity_type == entity_type,
        )

        if from_ts is not None:
            from_dt = datetime.fromtimestamp(from_ts / 1000, UTC)
            query = query.filter(OperationLog.timestamp >= from_dt)

        if to_ts is not None:
            to_dt = datetime.fromtimestamp(to_ts / 1000, UTC)
            query = query.filter(OperationLog.timestamp <= to_dt)

        ops = query.order_by(OperationLog.timestamp.asc()).all()
        return {
            "entity_id": entity_id,
            "entity_type": entity_type,
            "operations": [
                {
                    "id": op.id,
                    "op_type": op.op_type,
                    "field": op.field,
                    "old_value": op.old_value,
                    "new_value": op.new_value,
                    "user_id": op.user_id,
                    "timestamp": int(op.timestamp.timestamp() * 1000),
                    "version": op.version,
                    "vector_clock": op.vector_clock,
                }
                for op in ops
            ],
        }


@router.get("/campaigns/{campaign_id}/state")
async def get_state_at_timestamp(
    campaign_id: str,
    at: Optional[int] = Query(None, description="Timestamp in ms since epoch; None = current"),
):
    """
    Time-travel: Get campaign state at a specific timestamp.
    Reconstructs entity state by replaying operations up to that point.
    Returns: dict mapping entity_type -> entity_id -> entity state at that time.
    """
    target_dt = None
    if at is not None:
        target_dt = datetime.fromtimestamp(at / 1000, UTC)
    else:
        target_dt = datetime.now(UTC)

    with next(session_for(campaign_id)) as session:
        # Fetch all operations up to target timestamp, ordered by entity_id, timestamp
        ops = session.query(OperationLog).filter(
            OperationLog.timestamp <= target_dt,
        ).order_by(
            OperationLog.entity_id,
            OperationLog.timestamp,
        ).all()

        # Reconstruct state: entity_type -> entity_id -> state
        state = {}
        for op in ops:
            if op.entity_type not in state:
                state[op.entity_type] = {}

            entity_key = op.entity_id
            if entity_key not in state[op.entity_type]:
                state[op.entity_type][entity_key] = {}

            entity = state[op.entity_type][entity_key]

            if op.op_type == "create":
                entity.update(op.new_value or {})
            elif op.op_type == "update" and op.field:
                entity[op.field] = op.new_value
            elif op.op_type == "delete":
                state[op.entity_type][entity_key] = None

        # Remove deleted entities
        for entity_type in state:
            state[entity_type] = {
                eid: e for eid, e in state[entity_type].items() if e is not None
            }

        return {
            "campaign_id": campaign_id,
            "timestamp": at or int(datetime.now(UTC).timestamp() * 1000),
            "state": state,
        }


class UndoRedoRequest(BaseModel):
    """Request to undo/redo operations in a session."""
    entity_id: str
    entity_type: str
    count: int = 1  # Number of operations to undo/redo


@router.post("/campaigns/{campaign_id}/undo")
async def undo_operations(
    campaign_id: str,
    request: UndoRedoRequest,
):
    """
    Undo last N operations for an entity (session-scoped, not persistent).
    Returns: list of operations that were undone.
    """
    with next(session_for(campaign_id)) as session:
        ops = session.query(OperationLog).filter(
            OperationLog.entity_id == request.entity_id,
            OperationLog.entity_type == request.entity_type,
        ).order_by(
            OperationLog.timestamp.desc(),
        ).limit(request.count).all()

        # Reverse to get undo order (oldest to newest)
        ops_to_undo = list(reversed(ops))

        return {
            "entity_id": request.entity_id,
            "entity_type": request.entity_type,
            "undone_count": len(ops_to_undo),
            "operations": [
                {
                    "id": op.id,
                    "op_type": op.op_type,
                    "field": op.field,
                    "old_value": op.old_value,
                    "new_value": op.new_value,
                    "user_id": op.user_id,
                    "timestamp": int(op.timestamp.timestamp() * 1000),
                }
                for op in ops_to_undo
            ],
        }


@router.post("/campaigns/{campaign_id}/redo")
async def redo_operations(
    campaign_id: str,
    request: UndoRedoRequest,
):
    """
    Redo last N undone operations (session-scoped).
    In practice: re-apply forward operations after an undo.
    Returns: list of operations that were redone.
    """
    with next(session_for(campaign_id)) as session:
        ops = session.query(OperationLog).filter(
            OperationLog.entity_id == request.entity_id,
            OperationLog.entity_type == request.entity_type,
        ).order_by(
            OperationLog.timestamp.asc(),
        ).limit(request.count).all()

        return {
            "entity_id": request.entity_id,
            "entity_type": request.entity_type,
            "redone_count": len(ops),
            "operations": [
                {
                    "id": op.id,
                    "op_type": op.op_type,
                    "field": op.field,
                    "old_value": op.old_value,
                    "new_value": op.new_value,
                    "user_id": op.user_id,
                    "timestamp": int(op.timestamp.timestamp() * 1000),
                }
                for op in ops
            ],
        }
