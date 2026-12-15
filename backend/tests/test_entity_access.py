"""Tests for entity-level access control and field redaction."""

from app.services import entity_access


def test_redact_entity_fields_viewer():
    """VIEWER role should see redacted sensitive fields."""
    entity = {
        "id": "npc-1",
        "name": "Secret Agent",
        "description": "A mysterious figure",
        "secrets": "Actually a spy",
        "custom_fields": {"hidden_info": "classified"},
    }

    redacted = entity_access.redact_entity_fields(entity, "npc", "VIEWER")
    assert redacted["name"] == "Secret Agent"
    assert redacted.get("secrets") == "[REDACTED]"


def test_redact_entity_fields_dm():
    """DM role should see all fields."""
    entity = {
        "id": "npc-1",
        "name": "Secret Agent",
        "secrets": "Actually a spy",
        "custom_fields": {"hidden_info": "classified"},
    }

    redacted = entity_access.redact_entity_fields(entity, "npc", "DM")
    assert redacted["name"] == "Secret Agent"
    assert redacted.get("secrets") == "Actually a spy"


def test_redact_session_notes_viewer():
    """VIEWER should not see session notes."""
    entity = {
        "id": "session-1",
        "name": "Session 1",
        "notes": "Important plot points",
    }

    redacted = entity_access.redact_entity_fields(entity, "session", "VIEWER")
    assert redacted.get("notes") == "[REDACTED]"


def test_redact_session_notes_owner():
    """OWNER should see session notes."""
    entity = {
        "id": "session-1",
        "name": "Session 1",
        "notes": "Important plot points",
    }

    redacted = entity_access.redact_entity_fields(entity, "session", "OWNER")
    assert redacted["notes"] == "Important plot points"


def test_no_sensitive_fields_no_redaction():
    """Entities without sensitive fields should not be modified."""
    entity = {
        "id": "faction-1",
        "name": "Great Faction",
        "description": "A faction",
    }

    redacted = entity_access.redact_entity_fields(entity, "faction", "VIEWER")
    assert redacted == entity
