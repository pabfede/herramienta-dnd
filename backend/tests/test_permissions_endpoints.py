"""Integration tests for permission endpoints."""

import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client():
    """Test client for FastAPI app."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def campaign_id():
    """Create a test campaign first."""
    # In a real app, this would create a campaign via the API
    return "test-campaign-endpoints"


class TestPermissionEndpoints:
    """Test permission management endpoints."""

    def test_set_permission_endpoint(self, client, campaign_id):
        """Test PATCH /api/campaigns/{id}/permissions endpoint."""
        response = client.patch(
            f"/api/campaigns/{campaign_id}/permissions",
            json={
                "user_id": "alice-001",
                "user_name": "Alice",
                "role": "OWNER",
                "assigned_by": "system",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == "alice-001"
        assert data["role"] == "OWNER"
        assert data["campaign_id"] == campaign_id

    def test_list_permissions_endpoint(self, client, campaign_id):
        """Test GET /api/campaigns/{id}/permissions endpoint."""
        # First set some permissions
        client.patch(
            f"/api/campaigns/{campaign_id}/permissions",
            json={
                "user_id": "alice-001",
                "user_name": "Alice",
                "role": "OWNER",
                "assigned_by": "system",
            },
        )

        client.patch(
            f"/api/campaigns/{campaign_id}/permissions",
            json={
                "user_id": "bob-002",
                "user_name": "Bob",
                "role": "DM",
                "assigned_by": "alice-001",
            },
        )

        # Then list them
        response = client.get(f"/api/campaigns/{campaign_id}/permissions")
        assert response.status_code == 200
        perms = response.json()
        assert len(perms) >= 2

    def test_get_audit_log_endpoint(self, client, campaign_id):
        """Test GET /api/campaigns/{id}/audit endpoint."""
        response = client.get(f"/api/campaigns/{campaign_id}/audit")
        assert response.status_code == 200
        logs = response.json()
        assert isinstance(logs, list)

    def test_get_audit_log_with_filters(self, client, campaign_id):
        """Test audit log filtering."""
        # Filter by entity type
        response = client.get(
            f"/api/campaigns/{campaign_id}/audit?entity_type=npc"
        )
        assert response.status_code == 200

        # Filter by user
        response = client.get(
            f"/api/campaigns/{campaign_id}/audit?user_id=alice-001"
        )
        assert response.status_code == 200

    def test_approve_audit_change_endpoint(self, client, campaign_id):
        """Test POST /api/campaigns/{id}/audit/{audit_id}/approve endpoint."""
        # This would require creating an audit log entry first
        # For now, test that the endpoint exists and handles missing ID gracefully
        response = client.post(
            f"/api/campaigns/{campaign_id}/audit/nonexistent-id/approve",
            params={"approved_by": "alice-001"},
        )
        assert response.status_code == 404
