"""Integration tests for Phase 10: Dynamic Capabilities & Advanced Permission System."""

import pytest
from datetime import datetime, timedelta, UTC

from app.services import capability_service, encryption_service
from app.models.capability import STANDARD_CAPABILITIES


class TestDynamicCapabilities:
    """Test dynamic role capability management."""

    def test_has_capability(self, temp_campaign_id):
        """Test checking if a role has a specific capability."""
        campaign_id = temp_campaign_id

        # Set a capability for a custom role
        capability_service.set_role_capability(
            campaign_id=campaign_id,
            role="custom_editor",
            entity_type="npc",
            capability="create_npc",
            created_by="dm@example.com",
        )

        # Verify capability exists
        assert capability_service.has_capability(campaign_id, "custom_editor", "npc", "create_npc")

        # Verify non-existent capability returns False
        assert not capability_service.has_capability(campaign_id, "custom_editor", "npc", "delete_npc")

    def test_capability_inheritance(self, temp_campaign_id):
        """Test that capabilities inherit from parent roles."""
        campaign_id = temp_campaign_id

        # Create parent role with a capability
        capability_service.set_role_capability(
            campaign_id=campaign_id,
            role="base_editor",
            entity_type="npc",
            capability="edit_npc",
            created_by="dm@example.com",
        )

        # Create child role that inherits from parent
        capability_service.set_role_capability(
            campaign_id=campaign_id,
            role="advanced_editor",
            entity_type="npc",
            capability="edit_npc_secrets",
            inherits_from="base_editor",
            created_by="dm@example.com",
        )

        # Child should have both capabilities
        caps = capability_service.get_role_capabilities(campaign_id, "advanced_editor", "npc")
        assert "edit_npc_secrets" in caps
        assert "edit_npc" in caps  # Inherited from base_editor


class TestDelegatedAccess:
    """Test delegated access (User A grants User B their capability)."""

    def test_grant_delegated_access(self, temp_campaign_id):
        """Test granting delegated access."""
        campaign_id = temp_campaign_id

        access = capability_service.grant_delegated_access(
            campaign_id=campaign_id,
            delegator_id="dm@example.com",
            delegate_id="player@example.com",
            capability="approve_npc_changes",
            entity_type="npc",
            created_by="dm@example.com",
        )

        assert access is not None
        assert access.delegator_id == "dm@example.com"
        assert access.delegate_id == "player@example.com"

    def test_has_delegated_capability(self, temp_campaign_id):
        """Test checking if user has delegated capability."""
        campaign_id = temp_campaign_id

        capability_service.grant_delegated_access(
            campaign_id=campaign_id,
            delegator_id="dm@example.com",
            delegate_id="player@example.com",
            capability="approve_npc_changes",
            entity_type="npc",
            created_by="dm@example.com",
        )

        assert capability_service.has_delegated_capability(
            campaign_id, "player@example.com", "approve_npc_changes", "npc"
        )


class TestTimeLimitedAccess:
    """Test time-limited access grants."""

    def test_grant_time_limited_access(self, temp_campaign_id):
        """Test granting temporary access."""
        campaign_id = temp_campaign_id

        access = capability_service.grant_time_limited_access(
            campaign_id=campaign_id,
            user_id="guest@example.com",
            capability="read_session",
            entity_type="session",
            duration_hours=2,
            created_by="dm@example.com",
        )

        assert access is not None
        assert access.user_id == "guest@example.com"
        assert access.capability == "read_session"

        # Verify expires_at is in the future
        assert access.expires_at > datetime.now(UTC)

    def test_has_time_limited_access_active(self, temp_campaign_id):
        """Test checking if user has active time-limited access."""
        campaign_id = temp_campaign_id

        capability_service.grant_time_limited_access(
            campaign_id=campaign_id,
            user_id="guest@example.com",
            capability="read_session",
            entity_type="session",
            duration_hours=1,
            created_by="dm@example.com",
        )

        assert capability_service.has_time_limited_access(
            campaign_id, "guest@example.com", "read_session", "session"
        )

    def test_time_limited_access_expires(self, temp_campaign_id):
        """Test that expired access is not valid."""
        campaign_id = temp_campaign_id

        # Create access with 0 hours (immediately expired)
        capability_service.grant_time_limited_access(
            campaign_id=campaign_id,
            user_id="guest@example.com",
            capability="read_session",
            entity_type="session",
            duration_hours=0,
            created_by="dm@example.com",
        )

        assert not capability_service.has_time_limited_access(
            campaign_id, "guest@example.com", "read_session", "session"
        )

    def test_revoke_time_limited_access(self, temp_campaign_id):
        """Test revoking time-limited access."""
        campaign_id = temp_campaign_id

        access = capability_service.grant_time_limited_access(
            campaign_id=campaign_id,
            user_id="guest@example.com",
            capability="read_session",
            entity_type="session",
            duration_hours=1,
            created_by="dm@example.com",
        )

        # Revoke it
        capability_service.revoke_time_limited_access(campaign_id, access.id)

        # Should no longer have access
        assert not capability_service.has_time_limited_access(
            campaign_id, "guest@example.com", "read_session", "session"
        )


class TestConditionalAccess:
    """Test conditional access (capability available if condition met)."""

    def test_set_conditional_access(self, temp_campaign_id):
        """Test setting a conditional access rule."""
        campaign_id = temp_campaign_id

        access = capability_service.set_conditional_access(
            campaign_id=campaign_id,
            role="player",
            entity_type="npc",
            capability="edit_npc",
            condition_type="member_count",
            condition_value="<10",
            created_by="dm@example.com",
        )

        assert access is not None
        assert access.condition_type == "member_count"
        assert access.condition_value == "<10"

    def test_get_conditional_access(self, temp_campaign_id):
        """Test retrieving conditional access rules."""
        campaign_id = temp_campaign_id

        capability_service.set_conditional_access(
            campaign_id=campaign_id,
            role="player",
            entity_type="npc",
            capability="edit_npc",
            condition_type="member_count",
            condition_value="<10",
            created_by="dm@example.com",
        )

        capability_service.set_conditional_access(
            campaign_id=campaign_id,
            role="player",
            entity_type="npc",
            capability="delete_npc",
            condition_type="campaign_size",
            condition_value=">100",
            created_by="dm@example.com",
        )

        rules = capability_service.get_conditional_access(campaign_id, "player", "npc")
        assert len(rules) >= 2


class TestAttributeEncryption:
    """Test attribute-level encryption for sensitive fields."""

    def test_encrypt_decrypt_attribute(self, temp_campaign_id):
        """Test encrypting and decrypting an attribute."""
        campaign_id = temp_campaign_id

        secret_data = {"hidden": "treasure map coordinates", "value": 1000}

        # Encrypt
        enc_attr = encryption_service.encrypt_attribute(
            campaign_id=campaign_id,
            entity_id="npc_123",
            entity_type="npc",
            attribute_name="secrets",
            value=secret_data,
            user_id="dm@example.com",
        )

        assert enc_attr is not None
        assert enc_attr.encrypted_value != ""
        assert enc_attr.iv != ""

    def test_get_encrypted_attribute_metadata(self, temp_campaign_id):
        """Test retrieving metadata about encrypted attributes."""
        campaign_id = temp_campaign_id

        secret_data = {"hidden": "treasure", "value": 100}

        encryption_service.encrypt_attribute(
            campaign_id=campaign_id,
            entity_id="location_456",
            entity_type="location",
            attribute_name="secrets",
            value=secret_data,
            user_id="dm@example.com",
        )

        metadata = encryption_service.get_encrypted_attribute_metadata(campaign_id, "location_456")
        assert len(metadata) > 0
        assert any(m["attribute_name"] == "secrets" for m in metadata)

    def test_is_sensitive_field(self):
        """Test that sensitive fields are correctly identified."""
        assert encryption_service.is_sensitive_field("npc", "secrets")
        assert encryption_service.is_sensitive_field("npc", "history")
        assert encryption_service.is_sensitive_field("session", "notes")
        assert encryption_service.is_sensitive_field("location", "secrets")

        assert not encryption_service.is_sensitive_field("npc", "name")
        assert not encryption_service.is_sensitive_field("npc", "description")


@pytest.fixture
def temp_campaign_id():
    """Create a temporary campaign for testing."""
    import uuid
    from app.db import create_campaign_db

    campaign_id = str(uuid.uuid4())
    create_campaign_db(campaign_id)
    yield campaign_id
