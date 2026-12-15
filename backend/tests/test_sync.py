from datetime import datetime, timedelta, UTC

import pytest


def test_sync_empty_since_beginning(client):
    """Test syncing all changes from the beginning of time."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "Sync Test"})
    assert create_resp.status_code == 201
    campaign_id = create_resp.json()["id"]

    # Create NPC
    npc_resp = client.post(
        f"/api/campaigns/{campaign_id}/npcs",
        json={"name": "Gandalf", "description": "Wizard"},
    )
    assert npc_resp.status_code == 201

    # Sync from way in the past
    past = datetime.now(UTC) - timedelta(days=1)
    sync_resp = client.get(f"/api/campaigns/{campaign_id}/sync?since={past.isoformat()}")
    assert sync_resp.status_code == 200
    sync_data = sync_resp.json()
    assert "npc" in sync_data
    assert len(sync_data["npc"]) > 0
    assert any(e["name"] == "Gandalf" for e in sync_data["npc"])


def test_sync_since_after_creation_returns_empty(client):
    """Test syncing returns empty when syncing after all changes."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "Sync Test 2"})
    assert create_resp.status_code == 201
    campaign_id = create_resp.json()["id"]

    # Create NPC
    client.post(
        f"/api/campaigns/{campaign_id}/npcs",
        json={"name": "Frodo", "description": "Hobbit"},
    )

    # Sync from future (after everything)
    future = datetime.now(UTC) + timedelta(hours=1)
    sync_resp = client.get(f"/api/campaigns/{campaign_id}/sync?since={future.isoformat()}")
    assert sync_resp.status_code == 200
    sync_data = sync_resp.json()
    assert len(sync_data.get("npc", [])) == 0


def test_sync_tracks_updates(client):
    """Test that updates are tracked in sync."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "Update Test"})
    campaign_id = create_resp.json()["id"]

    # Create NPC
    npc_resp = client.post(
        f"/api/campaigns/{campaign_id}/npcs",
        json={"name": "Aragorn", "description": "Ranger"},
    )
    npc_id = npc_resp.json()["id"]
    npc_v1 = npc_resp.json()["version"]

    # Checkpoint: sync now to get creation
    checkpoint = datetime.now(UTC)

    # Update NPC
    update_resp = client.patch(
        f"/api/campaigns/{campaign_id}/npcs/{npc_id}",
        json={"description": "King"},
    )
    assert update_resp.status_code == 200
    npc_v2 = update_resp.json()["version"]
    assert npc_v2 > npc_v1, "Version should increment on update"

    # Sync after checkpoint
    sync_resp = client.get(f"/api/campaigns/{campaign_id}/sync?since={checkpoint.isoformat()}")
    assert sync_resp.status_code == 200
    sync_data = sync_resp.json()
    npc_changes = sync_data.get("npc", [])
    assert len(npc_changes) > 0
    update_entry = next((e for e in npc_changes if e["action"] == "update"), None)
    assert update_entry is not None
    assert update_entry["version"] == npc_v2


def test_incremental_backup(client):
    """Test incremental backup returns only changed entities."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "Backup Test"})
    campaign_id = create_resp.json()["id"]

    # Create multiple entities
    npc_resp = client.post(
        f"/api/campaigns/{campaign_id}/npcs",
        json={"name": "Legolas", "description": "Archer"},
    )
    loc_resp = client.post(
        f"/api/campaigns/{campaign_id}/locations",
        json={"name": "Rivendell", "description": "Elven realm"},
    )

    checkpoint = datetime.now(UTC)

    # Create another NPC after checkpoint
    npc2_resp = client.post(
        f"/api/campaigns/{campaign_id}/npcs",
        json={"name": "Gimli", "description": "Dwarf"},
    )
    assert npc2_resp.status_code == 201

    # Incremental backup should only return the second NPC
    backup_resp = client.get(
        f"/api/campaigns/{campaign_id}/backup/incremental?since={checkpoint.isoformat()}"
    )
    assert backup_resp.status_code == 200
    backup_data = backup_resp.json()
    entities = backup_data.get("entities", {})
    assert "npc" in entities
    assert len(entities["npc"]) == 1
    assert entities["npc"][0]["name"] == "Gimli"


def test_last_write_wins_conflict(client):
    """Test that last-write-wins resolution is applied."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "Conflict Test"})
    campaign_id = create_resp.json()["id"]

    # Create NPC v1
    npc_resp = client.post(
        f"/api/campaigns/{campaign_id}/npcs",
        json={"name": "Boromir", "description": "Warrior"},
    )
    npc_id = npc_resp.json()["id"]

    # Checkpoint for sync
    checkpoint = datetime.now(UTC)

    # Update v2
    update_resp = client.patch(
        f"/api/campaigns/{campaign_id}/npcs/{npc_id}",
        json={"description": "Noble warrior"},
    )
    v2 = update_resp.json()["version"]

    # Update v3 (simulating another client update)
    update_resp2 = client.patch(
        f"/api/campaigns/{campaign_id}/npcs/{npc_id}",
        json={"description": "Tragic hero"},
    )
    v3 = update_resp2.json()["version"]
    assert v3 > v2

    # Sync should return only the latest change (v3)
    sync_resp = client.get(f"/api/campaigns/{campaign_id}/sync?since={checkpoint.isoformat()}")
    sync_data = sync_resp.json()
    npc_changes = sync_data.get("npc", [])
    # Last write wins: should only see the final update
    final_versions = [e["version"] for e in npc_changes if e["id"] == npc_id]
    assert v3 in final_versions


def test_sync_includes_deletes(client):
    """Test that deletes are tracked in sync log."""
    # Create campaign
    create_resp = client.post("/api/campaigns", json={"name": "Delete Test"})
    campaign_id = create_resp.json()["id"]

    # Create NPC
    npc_resp = client.post(
        f"/api/campaigns/{campaign_id}/npcs",
        json={"name": "Sauron", "description": "Enemy"},
    )
    npc_id = npc_resp.json()["id"]

    checkpoint = datetime.now(UTC)

    # Delete NPC
    del_resp = client.delete(f"/api/campaigns/{campaign_id}/npcs/{npc_id}")
    assert del_resp.status_code == 204

    # Sync should show delete
    sync_resp = client.get(f"/api/campaigns/{campaign_id}/sync?since={checkpoint.isoformat()}")
    sync_data = sync_resp.json()
    npc_changes = sync_data.get("npc", [])
    delete_entry = next((e for e in npc_changes if e["action"] == "delete"), None)
    assert delete_entry is not None
    assert delete_entry["id"] == npc_id
