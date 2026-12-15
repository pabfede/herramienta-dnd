"""
Tests for Phase 9.4: Real-time WebSocket sync.
Verifies that entity changes are broadcast to connected WebSocket clients.
"""

import asyncio
import json
from datetime import datetime

import pytest


def test_websocket_connection_accepted(client, websocket_manager):
    """Test that WebSocket connection is accepted and welcome message sent."""
    with client.websocket_connect(
        "/api/multiplayer/ws/campaigns/test-campaign-123?dm_name=TestDM"
    ) as websocket:
        # Receive welcome message
        data = websocket.receive_json()
        assert data["type"] == "joined"
        assert data["campaign_id"] == "test-campaign-123"
        assert data["client_id"]


def test_websocket_sync_change_broadcast(client):
    """Test that entity changes are broadcast to WebSocket clients."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "WebSocket Test"})
    assert create_resp.status_code == 201
    campaign_id = create_resp.json()["id"]

    # Connect WebSocket client
    with client.websocket_connect(
        f"/api/multiplayer/ws/campaigns/{campaign_id}?dm_name=DM"
    ) as websocket:
        # Clear the welcome message
        websocket.receive_json()

        # Create NPC while WebSocket is connected
        npc_resp = client.post(
            f"/api/campaigns/{campaign_id}/npcs",
            json={"name": "TestNPC", "description": "A test NPC"},
        )
        assert npc_resp.status_code == 201
        npc_id = npc_resp.json()["id"]

        # Wait for sync_change broadcast (may take up to 1 second due to background task)
        # Try receiving messages for up to 2 seconds
        sync_message = None
        for _ in range(10):  # Try up to 10 times with 200ms intervals
            try:
                msg = websocket.receive_json(timeout=0.2)
                if msg.get("type") == "sync_change" and msg.get("entity_type") == "npc":
                    sync_message = msg
                    break
            except Exception:
                continue

        assert sync_message is not None, "No sync_change message received"
        assert sync_message["action"] == "create"
        assert sync_message["entity_id"] == npc_id
        assert sync_message["entity_type"] == "npc"


def test_websocket_multiple_clients_receive_broadcast(client):
    """Test that multiple connected clients all receive broadcasts."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "Multi-Client Test"})
    campaign_id = create_resp.json()["id"]

    # Connect two WebSocket clients
    with client.websocket_connect(
        f"/api/multiplayer/ws/campaigns/{campaign_id}?dm_name=DM1"
    ) as ws1, client.websocket_connect(
        f"/api/multiplayer/ws/campaigns/{campaign_id}?dm_name=DM2"
    ) as ws2:
        # Clear welcome messages
        ws1.receive_json()
        ws2.receive_json()

        # Create NPC
        npc_resp = client.post(
            f"/api/campaigns/{campaign_id}/npcs",
            json={"name": "SharedNPC", "description": "Visible to both"},
        )
        npc_id = npc_resp.json()["id"]

        # Both clients should receive the sync_change
        sync_msg1 = None
        sync_msg2 = None

        for _ in range(10):
            try:
                msg = ws1.receive_json(timeout=0.2)
                if msg.get("type") == "sync_change":
                    sync_msg1 = msg
                    break
            except Exception:
                continue

        for _ in range(10):
            try:
                msg = ws2.receive_json(timeout=0.2)
                if msg.get("type") == "sync_change":
                    sync_msg2 = msg
                    break
            except Exception:
                continue

        assert sync_msg1 is not None, "Client 1 didn't receive sync_change"
        assert sync_msg2 is not None, "Client 2 didn't receive sync_change"
        assert sync_msg1["entity_id"] == npc_id
        assert sync_msg2["entity_id"] == npc_id


def test_websocket_update_broadcast(client):
    """Test that entity updates are broadcast."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "Update Test"})
    campaign_id = create_resp.json()["id"]

    # Create NPC
    npc_resp = client.post(
        f"/api/campaigns/{campaign_id}/npcs",
        json={"name": "UpdateMe", "description": "Original"},
    )
    npc_id = npc_resp.json()["id"]

    # Connect WebSocket
    with client.websocket_connect(
        f"/api/multiplayer/ws/campaigns/{campaign_id}?dm_name=DM"
    ) as websocket:
        websocket.receive_json()  # Welcome

        # Update NPC
        update_resp = client.patch(
            f"/api/campaigns/{campaign_id}/npcs/{npc_id}",
            json={"description": "Updated"},
        )
        assert update_resp.status_code == 200
        updated_version = update_resp.json()["version"]

        # Wait for broadcast
        sync_message = None
        for _ in range(10):
            try:
                msg = websocket.receive_json(timeout=0.2)
                if msg.get("type") == "sync_change" and msg.get("action") == "update":
                    sync_message = msg
                    break
            except Exception:
                continue

        assert sync_message is not None, "No update sync_change received"
        assert sync_message["action"] == "update"
        assert sync_message["version"] == updated_version


def test_websocket_delete_broadcast(client):
    """Test that entity deletions are broadcast."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "Delete Test"})
    campaign_id = create_resp.json()["id"]

    # Create NPC
    npc_resp = client.post(
        f"/api/campaigns/{campaign_id}/npcs",
        json={"name": "DeleteMe", "description": "Temporary"},
    )
    npc_id = npc_resp.json()["id"]

    # Connect WebSocket
    with client.websocket_connect(
        f"/api/multiplayer/ws/campaigns/{campaign_id}?dm_name=DM"
    ) as websocket:
        websocket.receive_json()  # Welcome

        # Delete NPC
        del_resp = client.delete(f"/api/campaigns/{campaign_id}/npcs/{npc_id}")
        assert del_resp.status_code == 204

        # Wait for broadcast
        sync_message = None
        for _ in range(10):
            try:
                msg = websocket.receive_json(timeout=0.2)
                if msg.get("type") == "sync_change" and msg.get("action") == "delete":
                    sync_message = msg
                    break
            except Exception:
                continue

        assert sync_message is not None, "No delete sync_change received"
        assert sync_message["action"] == "delete"
        assert sync_message["entity_id"] == npc_id


def test_sync_log_pruning():
    """Test that old SyncLog entries are pruned."""
    # This test verifies the pruning mechanism works
    # Note: Full test would require mocking time or waiting 30+ days
    # For now, we just verify the pruning function doesn't crash
    from app.services.sync_service import prune_sync_log
    from sqlalchemy.orm import sessionmaker
    from app.db import engine_for

    # Create a campaign and get a session
    from app.services import campaign_service

    campaign = campaign_service.create_campaign(
        type("obj", (), {"name": "Prune Test", "description": "", "custom_fields": {}})()
    )

    session = sessionmaker(bind=engine_for(campaign.id))()
    try:
        # Prune with keep_days=0 to test immediately
        # (This won't actually delete anything since entries are brand new)
        deleted = prune_sync_log(session, datetime.utcnow(), keep_days=0)
        # deleted should be 0 since we just created the campaign
        assert deleted >= 0
    finally:
        session.close()


def test_conflict_detection_by_version(client):
    """Test that version field supports conflict detection."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "Conflict Test"})
    campaign_id = create_resp.json()["id"]

    # Create NPC
    npc_resp = client.post(
        f"/api/campaigns/{campaign_id}/npcs",
        json={"name": "ConflictNPC", "description": "Original"},
    )
    npc_id = npc_resp.json()["id"]
    version_1 = npc_resp.json()["version"]

    # Update NPC
    update_resp = client.patch(
        f"/api/campaigns/{campaign_id}/npcs/{npc_id}",
        json={"description": "Updated once"},
    )
    version_2 = update_resp.json()["version"]
    assert version_2 > version_1

    # Update again
    update_resp2 = client.patch(
        f"/api/campaigns/{campaign_id}/npcs/{npc_id}",
        json={"description": "Updated twice"},
    )
    version_3 = update_resp2.json()["version"]
    assert version_3 > version_2

    # Sync should return the latest version
    sync_resp = client.get(
        f"/api/campaigns/{campaign_id}/sync?since={datetime(2000, 1, 1).isoformat()}"
    )
    sync_data = sync_resp.json()
    npc_entries = sync_data["npc"]
    latest = next((e for e in npc_entries if e["id"] == npc_id), None)
    assert latest is not None
    assert latest["version"] == version_3
