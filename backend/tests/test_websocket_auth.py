"""
Tests for WebSocket authentication and presence tracking.
"""

import pytest
import json
from fastapi.testclient import TestClient
from app.main import app
from app.middleware.websocket_auth import create_token, verify_token, extract_token_from_query
from app.services.multiplayer import multiplayer_manager

client = TestClient(app)


class TestJWTAuth:
    """JWT token creation and verification."""

    def test_create_token(self):
        """Should create a valid JWT token."""
        token = create_token("user123", "Alice")
        assert isinstance(token, str)
        assert len(token) > 0

    def test_verify_token(self):
        """Should verify a valid token."""
        token = create_token("user123", "Alice")
        payload = verify_token(token)
        assert payload is not None
        assert payload["sub"] == "user123"
        assert payload["name"] == "Alice"

    def test_verify_invalid_token(self):
        """Should reject an invalid token."""
        payload = verify_token("invalid-token")
        assert payload is None

    def test_extract_token_from_query(self):
        """Should extract token from query string."""
        token = create_token("user123", "Alice")
        query = f"token={token}&entity_types=npc,location"
        extracted = extract_token_from_query(query)
        assert extracted == token

    def test_extract_token_missing(self):
        """Should return None if token not in query."""
        query = "entity_types=npc,location"
        extracted = extract_token_from_query(query)
        assert extracted is None


class TestMultiplayerPresence:
    """Presence tracking and user activity."""

    def test_join_campaign(self):
        """User should join a campaign and appear in presence."""
        multiplayer_manager.rooms.clear()
        multiplayer_manager.client_to_campaign.clear()

        room = multiplayer_manager.join_campaign(
            "client1", "campaign1", "user1", "Alice", "#3B82F6"
        )

        assert "client1" in room.collaborators
        assert room.collaborators["client1"].user_name == "Alice"

    def test_presence_summary(self):
        """Should return presence summary with active users."""
        multiplayer_manager.rooms.clear()
        multiplayer_manager.client_to_campaign.clear()

        multiplayer_manager.join_campaign(
            "client1", "campaign1", "user1", "Alice", "#3B82F6"
        )
        multiplayer_manager.join_campaign(
            "client2", "campaign1", "user2", "Bob", "#EC4899"
        )

        presence = multiplayer_manager.get_campaign_presence("campaign1")
        assert len(presence) == 2
        assert presence[0]["user_name"] in ["Alice", "Bob"]

    def test_leave_campaign(self):
        """User should leave campaign and disappear from presence."""
        multiplayer_manager.rooms.clear()
        multiplayer_manager.client_to_campaign.clear()

        multiplayer_manager.join_campaign(
            "client1", "campaign1", "user1", "Alice", "#3B82F6"
        )
        assert len(multiplayer_manager.get_campaign_presence("campaign1")) == 1

        multiplayer_manager.leave_campaign("client1")
        assert len(multiplayer_manager.get_campaign_presence("campaign1")) == 0

    def test_update_activity(self):
        """Update activity should refresh last_activity timestamp."""
        multiplayer_manager.rooms.clear()
        multiplayer_manager.client_to_campaign.clear()

        multiplayer_manager.join_campaign(
            "client1", "campaign1", "user1", "Alice", "#3B82F6"
        )
        room = multiplayer_manager.rooms["campaign1"]
        old_activity = room.collaborators["client1"].last_activity

        import time
        time.sleep(0.1)
        multiplayer_manager.update_activity("client1")
        new_activity = room.collaborators["client1"].last_activity

        assert new_activity > old_activity


class TestConflictTracking:
    """Conflict escalation and resolution."""

    def test_record_conflict(self):
        """Should record an unresolved conflict."""
        multiplayer_manager.rooms.clear()
        multiplayer_manager.client_to_campaign.clear()

        multiplayer_manager.join_campaign(
            "client1", "campaign1", "user1", "Alice", "#3B82F6"
        )

        multiplayer_manager.record_conflict(
            "campaign1",
            "npc1",
            "user1",
            {"name": "Remote NPC"},
            {"name": "Local NPC"},
        )

        conflicts = multiplayer_manager.get_conflicts("campaign1")
        assert len(conflicts) == 1
        assert conflicts[0]["entity_id"] == "npc1"

    def test_resolve_conflict(self):
        """Should mark conflict as resolved."""
        multiplayer_manager.rooms.clear()
        multiplayer_manager.client_to_campaign.clear()

        multiplayer_manager.join_campaign(
            "client1", "campaign1", "user1", "Alice", "#3B82F6"
        )

        multiplayer_manager.record_conflict(
            "campaign1", "npc1", "user1", {"name": "Remote"}, {"name": "Local"}
        )
        assert len(multiplayer_manager.get_conflicts("campaign1")) == 1

        multiplayer_manager.resolve_conflict("campaign1", "npc1")
        assert len(multiplayer_manager.get_conflicts("campaign1")) == 0


class TestSelectiveSync:
    """Subscription and entity type filtering."""

    def test_set_subscription(self):
        """Should set subscribed entity types."""
        multiplayer_manager.rooms.clear()
        multiplayer_manager.client_to_campaign.clear()

        multiplayer_manager.join_campaign(
            "client1", "campaign1", "user1", "Alice", "#3B82F6"
        )

        multiplayer_manager.set_subscription("client1", ["npc", "location"])
        subscribed = multiplayer_manager.get_subscription("client1")

        assert "npc" in subscribed
        assert "location" in subscribed
        assert "encounter" not in subscribed

    def test_subscription_default(self):
        """Should default to all entity types."""
        multiplayer_manager.rooms.clear()
        multiplayer_manager.client_to_campaign.clear()

        multiplayer_manager.join_campaign(
            "client1", "campaign1", "user1", "Alice", "#3B82F6"
        )

        subscribed = multiplayer_manager.get_subscription("client1")
        assert len(subscribed) == 5  # All types


class TestAuthToken:
    """HTTP endpoint for generating auth tokens."""

    def test_get_auth_token(self):
        """Should generate auth token via HTTP endpoint."""
        response = client.post(
            "/api/multiplayer/auth/token?user_id=user123&user_name=Alice"
        )
        assert response.status_code == 200
        data = response.json()
        assert "token" in data
        assert data["expires_in_hours"] == 1

        # Verify token is valid
        payload = verify_token(data["token"])
        assert payload["sub"] == "user123"
        assert payload["name"] == "Alice"

    def test_get_auth_token_missing_params(self):
        """Should require user_id and user_name."""
        response = client.post("/api/multiplayer/auth/token")
        # FastAPI returns 422 for missing query params
        assert response.status_code in [422, 400]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
