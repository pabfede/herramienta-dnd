"""
Integration tests for Phase 9.7: Full CRDT & Operational History.
Tests operational history endpoints, time-travel, and undo/redo.
"""

import pytest
from fastapi.testclient import TestClient
from datetime import datetime, UTC
from time import time

from app.main import app
from app.db import session_for
from app.models.operation_log import OperationLog


@pytest.fixture
def client_with_campaign(tmp_path, monkeypatch):
    """Test client with a pre-created campaign."""
    from app.config import get_settings
    from app.db import _engine_cache

    monkeypatch.setenv("DND_DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    _engine_cache.clear()

    with TestClient(app) as test_client:
        # Create a campaign
        resp = test_client.post("/api/campaigns", json={"name": "Test Campaign"})
        campaign_id = resp.json()["id"]
        yield test_client, campaign_id

    _engine_cache.clear()
    get_settings.cache_clear()


class TestOperationalHistory:
    """Test operational history recording and retrieval."""

    def test_history_endpoint_returns_empty_for_new_entity(self, client_with_campaign):
        """History endpoint returns empty list for entity with no operations."""
        client, campaign_id = client_with_campaign

        resp = client.get(
            f"/api/multiplayer/campaigns/{campaign_id}/entities/npc/test-npc/history"
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["entity_id"] == "test-npc"
        assert result["entity_type"] == "npc"
        assert result["operations"] == []

    def test_record_operation_in_log(self, client_with_campaign):
        """Operations can be recorded and retrieved."""
        client, campaign_id = client_with_campaign

        # Manually record an operation
        with next(session_for(campaign_id)) as session:
            op = OperationLog(
                entity_id="npc1",
                entity_type="npc",
                op_type="create",
                field=None,
                old_value=None,
                new_value={"id": "npc1", "name": "Alice", "level": 1},
                user_id="user1",
                timestamp=datetime.now(UTC),
                version=1,
                vector_clock={"user1": 1},
            )
            session.add(op)
            session.commit()

        # Retrieve from history
        resp = client.get(
            f"/api/multiplayer/campaigns/{campaign_id}/entities/npc/npc1/history"
        )
        assert resp.status_code == 200
        result = resp.json()
        assert len(result["operations"]) == 1
        assert result["operations"][0]["op_type"] == "create"
        assert result["operations"][0]["user_id"] == "user1"
        assert result["operations"][0]["vector_clock"] == {"user1": 1}

    def test_history_filters_by_timestamp(self, client_with_campaign):
        """History filtering by timestamp range works."""
        client, campaign_id = client_with_campaign

        with next(session_for(campaign_id)) as session:
            ts1 = datetime.fromtimestamp(1700000000, UTC)
            ts2 = datetime.fromtimestamp(1700001000, UTC)
            ts3 = datetime.fromtimestamp(1700002000, UTC)

            ops = [
                OperationLog(
                    entity_id="npc1",
                    entity_type="npc",
                    op_type="create",
                    field=None,
                    old_value=None,
                    new_value={"id": "npc1", "name": "Alice"},
                    user_id="user1",
                    timestamp=ts1,
                    version=1,
                    vector_clock={"user1": 1},
                ),
                OperationLog(
                    entity_id="npc1",
                    entity_type="npc",
                    op_type="update",
                    field="level",
                    old_value=None,
                    new_value=5,
                    user_id="user1",
                    timestamp=ts2,
                    version=2,
                    vector_clock={"user1": 2},
                ),
                OperationLog(
                    entity_id="npc1",
                    entity_type="npc",
                    op_type="update",
                    field="description",
                    old_value=None,
                    new_value="Wizard",
                    user_id="user2",
                    timestamp=ts3,
                    version=3,
                    vector_clock={"user1": 2, "user2": 1},
                ),
            ]
            for op in ops:
                session.add(op)
            session.commit()

        # Filter: from ts1 to ts2 (should get 2 operations)
        from_ts = int(ts1.timestamp() * 1000)
        to_ts = int(ts2.timestamp() * 1000)
        resp = client.get(
            f"/api/multiplayer/campaigns/{campaign_id}/entities/npc/npc1/history",
            params={"from_ts": from_ts, "to_ts": to_ts},
        )
        assert resp.status_code == 200
        result = resp.json()
        assert len(result["operations"]) == 2
        assert result["operations"][0]["field"] is None  # create op
        assert result["operations"][1]["field"] == "level"  # update op


class TestTimeTravel:
    """Test time-travel state reconstruction."""

    def test_time_travel_state_at_timestamp(self, client_with_campaign):
        """State reconstruction at specific timestamp."""
        client, campaign_id = client_with_campaign

        with next(session_for(campaign_id)) as session:
            ts1 = datetime.fromtimestamp(1700000000, UTC)
            ts2 = datetime.fromtimestamp(1700001000, UTC)

            # Create NPC at ts1
            session.add(
                OperationLog(
                    entity_id="npc1",
                    entity_type="npc",
                    op_type="create",
                    field=None,
                    old_value=None,
                    new_value={"id": "npc1", "name": "Alice", "level": 1},
                    user_id="user1",
                    timestamp=ts1,
                    version=1,
                    vector_clock={"user1": 1},
                )
            )
            # Update level at ts2
            session.add(
                OperationLog(
                    entity_id="npc1",
                    entity_type="npc",
                    op_type="update",
                    field="level",
                    old_value=1,
                    new_value=5,
                    user_id="user1",
                    timestamp=ts2,
                    version=2,
                    vector_clock={"user1": 2},
                )
            )
            session.commit()

        # Time-travel to ts1 (before level update)
        at_ts = int(ts1.timestamp() * 1000)
        resp = client.get(
            f"/api/multiplayer/campaigns/{campaign_id}/state",
            params={"at": at_ts},
        )
        assert resp.status_code == 200
        state = resp.json()["state"]
        assert state["npc"]["npc1"]["name"] == "Alice"
        assert state["npc"]["npc1"]["level"] == 1

        # Time-travel to ts2 (after level update)
        at_ts = int(ts2.timestamp() * 1000)
        resp = client.get(
            f"/api/multiplayer/campaigns/{campaign_id}/state",
            params={"at": at_ts},
        )
        assert resp.status_code == 200
        state = resp.json()["state"]
        assert state["npc"]["npc1"]["level"] == 5

    def test_time_travel_includes_multiple_entity_types(self, client_with_campaign):
        """Time-travel reconstructs multiple entity types."""
        client, campaign_id = client_with_campaign

        with next(session_for(campaign_id)) as session:
            ts = datetime.fromtimestamp(1700000000, UTC)

            session.add(
                OperationLog(
                    entity_id="npc1",
                    entity_type="npc",
                    op_type="create",
                    field=None,
                    old_value=None,
                    new_value={"id": "npc1", "name": "Alice"},
                    user_id="user1",
                    timestamp=ts,
                    version=1,
                    vector_clock={"user1": 1},
                )
            )
            session.add(
                OperationLog(
                    entity_id="loc1",
                    entity_type="location",
                    op_type="create",
                    field=None,
                    old_value=None,
                    new_value={"id": "loc1", "name": "Tavern"},
                    user_id="user1",
                    timestamp=ts,
                    version=1,
                    vector_clock={"user1": 1},
                )
            )
            session.commit()

        resp = client.get(f"/api/multiplayer/campaigns/{campaign_id}/state")
        assert resp.status_code == 200
        state = resp.json()["state"]
        assert "npc" in state
        assert "location" in state
        assert state["npc"]["npc1"]["name"] == "Alice"
        assert state["location"]["loc1"]["name"] == "Tavern"

    def test_time_travel_handles_deletes(self, client_with_campaign):
        """Time-travel excludes deleted entities at current time."""
        client, campaign_id = client_with_campaign

        with next(session_for(campaign_id)) as session:
            ts1 = datetime.fromtimestamp(1700000000, UTC)
            ts2 = datetime.fromtimestamp(1700001000, UTC)

            # Create entity at ts1
            session.add(
                OperationLog(
                    entity_id="npc1",
                    entity_type="npc",
                    op_type="create",
                    field=None,
                    old_value=None,
                    new_value={"id": "npc1", "name": "Alice"},
                    user_id="user1",
                    timestamp=ts1,
                    version=1,
                    vector_clock={"user1": 1},
                )
            )
            # Delete at ts2
            session.add(
                OperationLog(
                    entity_id="npc1",
                    entity_type="npc",
                    op_type="delete",
                    field=None,
                    old_value={"id": "npc1", "name": "Alice"},
                    new_value=None,
                    user_id="user1",
                    timestamp=ts2,
                    version=2,
                    vector_clock={"user1": 2},
                )
            )
            session.commit()

        # At ts1: entity exists
        at_ts1 = int(ts1.timestamp() * 1000)
        resp = client.get(
            f"/api/multiplayer/campaigns/{campaign_id}/state",
            params={"at": at_ts1},
        )
        state = resp.json()["state"]
        assert "npc" in state and "npc1" in state["npc"]

        # At ts2: entity is deleted
        at_ts2 = int(ts2.timestamp() * 1000)
        resp = client.get(
            f"/api/multiplayer/campaigns/{campaign_id}/state",
            params={"at": at_ts2},
        )
        state = resp.json()["state"]
        assert "npc" not in state or "npc1" not in state.get("npc", {})


class TestUndoRedo:
    """Test undo/redo endpoints."""

    def test_undo_operations_returns_operations(self, client_with_campaign):
        """Undo endpoint returns list of undone operations."""
        client, campaign_id = client_with_campaign

        with next(session_for(campaign_id)) as session:
            ts = datetime.fromtimestamp(1700000000, UTC)
            session.add(
                OperationLog(
                    entity_id="npc1",
                    entity_type="npc",
                    op_type="create",
                    field=None,
                    old_value=None,
                    new_value={"id": "npc1", "name": "Alice"},
                    user_id="user1",
                    timestamp=ts,
                    version=1,
                    vector_clock={"user1": 1},
                )
            )
            session.commit()

        resp = client.post(
            f"/api/multiplayer/campaigns/{campaign_id}/undo",
            json={"entity_id": "npc1", "entity_type": "npc", "count": 1},
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["entity_id"] == "npc1"
        assert result["undone_count"] == 1
        assert len(result["operations"]) == 1
        assert result["operations"][0]["op_type"] == "create"

    def test_undo_respects_count(self, client_with_campaign):
        """Undo with count parameter respects limit."""
        client, campaign_id = client_with_campaign

        with next(session_for(campaign_id)) as session:
            for i in range(5):
                session.add(
                    OperationLog(
                        entity_id="npc1",
                        entity_type="npc",
                        op_type="update",
                        field="level",
                        old_value=i,
                        new_value=i + 1,
                        user_id="user1",
                        timestamp=datetime.fromtimestamp(1700000000 + (i + 1) * 100, UTC),
                        version=i + 2,
                        vector_clock={"user1": i + 2},
                    )
                )
            session.commit()

        resp = client.post(
            f"/api/multiplayer/campaigns/{campaign_id}/undo",
            json={"entity_id": "npc1", "entity_type": "npc", "count": 2},
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["undone_count"] == 2

    def test_redo_operations_returns_operations(self, client_with_campaign):
        """Redo endpoint returns list of redone operations."""
        client, campaign_id = client_with_campaign

        with next(session_for(campaign_id)) as session:
            session.add(
                OperationLog(
                    entity_id="npc1",
                    entity_type="npc",
                    op_type="create",
                    field=None,
                    old_value=None,
                    new_value={"id": "npc1", "name": "Alice"},
                    user_id="user1",
                    timestamp=datetime.fromtimestamp(1700000000, UTC),
                    version=1,
                    vector_clock={"user1": 1},
                )
            )
            session.commit()

        resp = client.post(
            f"/api/multiplayer/campaigns/{campaign_id}/redo",
            json={"entity_id": "npc1", "entity_type": "npc", "count": 1},
        )
        assert resp.status_code == 200
        result = resp.json()
        assert result["entity_id"] == "npc1"
        assert result["redone_count"] == 1
