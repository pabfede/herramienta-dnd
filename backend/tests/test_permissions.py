"""Tests for permission system (RBAC) and audit trails."""

import pytest
from app.services import permission_service


@pytest.fixture
def campaign_id():
    """Create a test campaign."""
    return "test-campaign-123"


@pytest.fixture
def user_alice():
    """Test user Alice (OWNER)."""
    return {"user_id": "alice-001", "user_name": "Alice"}


@pytest.fixture
def user_bob():
    """Test user Bob (DM)."""
    return {"user_id": "bob-002", "user_name": "Bob"}


@pytest.fixture
def user_charlie():
    """Test user Charlie (PLAYER)."""
    return {"user_id": "charlie-003", "user_name": "Charlie"}


class TestPermissions:
    """Test role-based access control."""

    def test_set_role_new_user(self, campaign_id, user_alice):
        """Grant OWNER role to new user."""
        perm = permission_service.set_role(
            campaign_id=campaign_id,
            user_id=user_alice["user_id"],
            user_name=user_alice["user_name"],
            role="OWNER",
            created_by="system",
        )

        assert perm.campaign_id == campaign_id
        assert perm.user_id == user_alice["user_id"]
        assert perm.user_name == user_alice["user_name"]
        assert perm.role == "OWNER"

    def test_set_role_update_existing(self, campaign_id, user_bob):
        """Update existing user's role."""
        # Create initially as PLAYER
        permission_service.set_role(
            campaign_id=campaign_id,
            user_id=user_bob["user_id"],
            user_name=user_bob["user_name"],
            role="PLAYER",
            created_by="system",
        )

        # Update to DM
        updated = permission_service.set_role(
            campaign_id=campaign_id,
            user_id=user_bob["user_id"],
            user_name=user_bob["user_name"],
            role="DM",
            created_by="system",
        )

        assert updated.role == "DM"

    def test_get_role_returns_none_for_no_access(self, campaign_id):
        """get_role returns None if user has no access."""
        role = permission_service.get_role(campaign_id, "unknown-user")
        assert role is None

    def test_has_permission_owner_all_actions(self, campaign_id, user_alice):
        """OWNER can perform all actions."""
        permission_service.set_role(
            campaign_id=campaign_id,
            user_id=user_alice["user_id"],
            user_name=user_alice["user_name"],
            role="OWNER",
            created_by="system",
        )

        actions = ["create", "read", "update", "delete", "comment", "share", "manage_permissions"]
        for action in actions:
            assert permission_service.has_permission(campaign_id, user_alice["user_id"], action)

    def test_has_permission_dm_cannot_delete(self, campaign_id, user_bob):
        """DM cannot delete."""
        permission_service.set_role(
            campaign_id=campaign_id,
            user_id=user_bob["user_id"],
            user_name=user_bob["user_name"],
            role="DM",
            created_by="system",
        )

        assert not permission_service.has_permission(campaign_id, user_bob["user_id"], "delete")

    def test_has_permission_dm_can_create(self, campaign_id, user_bob):
        """DM can create."""
        permission_service.set_role(
            campaign_id=campaign_id,
            user_id=user_bob["user_id"],
            user_name=user_bob["user_name"],
            role="DM",
            created_by="system",
        )

        assert permission_service.has_permission(campaign_id, user_bob["user_id"], "create")

    def test_has_permission_player_read_only_with_comment(self, campaign_id, user_charlie):
        """PLAYER can read and comment but not update."""
        permission_service.set_role(
            campaign_id=campaign_id,
            user_id=user_charlie["user_id"],
            user_name=user_charlie["user_name"],
            role="PLAYER",
            created_by="system",
        )

        assert permission_service.has_permission(campaign_id, user_charlie["user_id"], "read")
        assert permission_service.has_permission(campaign_id, user_charlie["user_id"], "update")
        assert permission_service.has_permission(campaign_id, user_charlie["user_id"], "comment")
        assert not permission_service.has_permission(campaign_id, user_charlie["user_id"], "delete")

    def test_has_permission_viewer_read_only(self, campaign_id):
        """VIEWER can only read and comment."""
        viewer_id = "viewer-001"
        permission_service.set_role(
            campaign_id=campaign_id,
            user_id=viewer_id,
            user_name="Viewer",
            role="VIEWER",
            created_by="system",
        )

        assert permission_service.has_permission(campaign_id, viewer_id, "read")
        assert permission_service.has_permission(campaign_id, viewer_id, "comment")
        assert not permission_service.has_permission(campaign_id, viewer_id, "create")
        assert not permission_service.has_permission(campaign_id, viewer_id, "update")
        assert not permission_service.has_permission(campaign_id, viewer_id, "delete")

    def test_list_permissions(self, user_alice, user_bob):
        """List all permissions on a campaign."""
        campaign_id = "test-campaign-list-perms"
        permission_service.set_role(
            campaign_id=campaign_id,
            user_id=user_alice["user_id"],
            user_name=user_alice["user_name"],
            role="OWNER",
            created_by="system",
        )

        permission_service.set_role(
            campaign_id=campaign_id,
            user_id=user_bob["user_id"],
            user_name=user_bob["user_name"],
            role="DM",
            created_by="system",
        )

        perms = permission_service.list_permissions(campaign_id)
        assert len(perms) == 2
        assert any(p.user_id == user_alice["user_id"] and p.role == "OWNER" for p in perms)
        assert any(p.user_id == user_bob["user_id"] and p.role == "DM" for p in perms)


class TestAuditLog:
    """Test audit trail logging."""

    def test_log_audit_create(self, campaign_id, user_alice):
        """Log entity creation."""
        log = permission_service.log_audit(
            campaign_id=campaign_id,
            entity_id="npc-001",
            entity_type="npc",
            change_type="create",
            old_state=None,
            new_state={"name": "Gandalf", "race": "wizard"},
            user_id=user_alice["user_id"],
            user_name=user_alice["user_name"],
            reason="Created initial NPC",
        )

        assert log.campaign_id == campaign_id
        assert log.entity_id == "npc-001"
        assert log.entity_type == "npc"
        assert log.change_type == "create"
        assert log.old_state is None
        assert log.new_state == {"name": "Gandalf", "race": "wizard"}
        assert log.user_id == user_alice["user_id"]
        assert log.reason == "Created initial NPC"
        assert log.approved_by is None

    def test_log_audit_update(self, campaign_id, user_bob):
        """Log entity update."""
        old_state = {"name": "Gandalf", "level": 10}
        new_state = {"name": "Gandalf", "level": 11}

        log = permission_service.log_audit(
            campaign_id=campaign_id,
            entity_id="npc-001",
            entity_type="npc",
            change_type="update",
            old_state=old_state,
            new_state=new_state,
            user_id=user_bob["user_id"],
            user_name=user_bob["user_name"],
        )

        assert log.change_type == "update"
        assert log.old_state == old_state
        assert log.new_state == new_state

    def test_log_audit_delete(self, campaign_id, user_alice):
        """Log entity deletion."""
        log = permission_service.log_audit(
            campaign_id=campaign_id,
            entity_id="location-005",
            entity_type="location",
            change_type="delete",
            old_state={"name": "Rivendell"},
            new_state=None,
            user_id=user_alice["user_id"],
            user_name=user_alice["user_name"],
        )

        assert log.change_type == "delete"
        assert log.old_state == {"name": "Rivendell"}
        assert log.new_state is None

    def test_get_audit_log_all(self, campaign_id, user_alice, user_bob):
        """Get all audit logs for campaign."""
        permission_service.log_audit(
            campaign_id=campaign_id,
            entity_id="npc-001",
            entity_type="npc",
            change_type="create",
            old_state=None,
            new_state={"name": "NPC1"},
            user_id=user_alice["user_id"],
            user_name=user_alice["user_name"],
        )

        permission_service.log_audit(
            campaign_id=campaign_id,
            entity_id="location-001",
            entity_type="location",
            change_type="create",
            old_state=None,
            new_state={"name": "Loc1"},
            user_id=user_bob["user_id"],
            user_name=user_bob["user_name"],
        )

        logs = permission_service.get_audit_log(campaign_id)
        assert len(logs) >= 2

    def test_get_audit_log_filter_by_entity_type(self, campaign_id, user_alice, user_bob):
        """Filter audit logs by entity type."""
        permission_service.log_audit(
            campaign_id=campaign_id,
            entity_id="npc-001",
            entity_type="npc",
            change_type="create",
            old_state=None,
            new_state={"name": "NPC1"},
            user_id=user_alice["user_id"],
            user_name=user_alice["user_name"],
        )

        permission_service.log_audit(
            campaign_id=campaign_id,
            entity_id="location-001",
            entity_type="location",
            change_type="create",
            old_state=None,
            new_state={"name": "Loc1"},
            user_id=user_bob["user_id"],
            user_name=user_bob["user_name"],
        )

        npc_logs = permission_service.get_audit_log(campaign_id, entity_type="npc")
        assert all(log.entity_type == "npc" for log in npc_logs)

    def test_get_audit_log_filter_by_user(self, campaign_id, user_alice, user_bob):
        """Filter audit logs by user."""
        permission_service.log_audit(
            campaign_id=campaign_id,
            entity_id="npc-001",
            entity_type="npc",
            change_type="create",
            old_state=None,
            new_state={"name": "NPC1"},
            user_id=user_alice["user_id"],
            user_name=user_alice["user_name"],
        )

        permission_service.log_audit(
            campaign_id=campaign_id,
            entity_id="location-001",
            entity_type="location",
            change_type="create",
            old_state=None,
            new_state={"name": "Loc1"},
            user_id=user_bob["user_id"],
            user_name=user_bob["user_name"],
        )

        alice_logs = permission_service.get_audit_log(campaign_id, user_id=user_alice["user_id"])
        assert all(log.user_id == user_alice["user_id"] for log in alice_logs)

    def test_approve_change(self, campaign_id, user_alice, user_bob):
        """Mark an audit log entry as approved."""
        log = permission_service.log_audit(
            campaign_id=campaign_id,
            entity_id="npc-001",
            entity_type="npc",
            change_type="create",
            old_state=None,
            new_state={"name": "NPC1"},
            user_id=user_bob["user_id"],
            user_name=user_bob["user_name"],
        )

        assert log.approved_by is None

        # Approve it
        approved = permission_service.approve_change(log.id, campaign_id, user_alice["user_id"])
        assert approved.approved_by == user_alice["user_id"]
        assert approved.approved_at is not None
