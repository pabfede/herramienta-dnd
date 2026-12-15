# Phase 9.9: Entity-Level Permissions & Advanced ACLs

**Status:** ✅ Implemented and tested

**Summary:** Entity-level access control with per-role visibility, field-level redaction, automatic filtering middleware, and access violation logging.

## Implementation Overview

### 1. Entity-Level Permissions Model

**File:** `backend/app/models/entity_permission.py`

Two new models:
- **EntityPermission**: Stores per-entity, per-role visibility levels
  - Fields: entity_id, role, permission (VISIBLE/EDITABLE/OWNER_ONLY/PUBLIC)
  - Inheritance: Entity defaults from campaign level, can override
  - Unique constraint: (entity_id, role) prevents duplicate role permissions

- **AccessViolation**: Immutable log of denied access attempts
  - Fields: entity_id, user_id, action, timestamp, denied_reason
  - Indexed by campaign, entity, user, timestamp for fast queries

### 2. Field-Level Visibility Service

**File:** `backend/app/services/entity_access.py`

Core logic:
- **SENSITIVE_FIELDS**: Define per entity type (session.notes, npc.secrets, location.history)
- **PERMISSION_LEVELS**: Map permission → allowed actions (PUBLIC/read, EDITABLE/read+edit, etc.)
- **redact_entity_fields()**: Returns copy of entity with [REDACTED] for unauthorized fields
  - Only OWNER/DM see full details
  - VIEWER/PLAYER see redacted versions
- **can_access_entity()**: Check if user has action permission on entity
  - Logs denied attempts to AccessViolation table
- **filter_accessible_entities()**: Filter list of entities user can see
  - Applies access check + field redaction to each entity

### 3. Entity Permission CRUD Service

**File:** `backend/app/services/entity_permission_service.py`

Operations:
- `set_entity_permission()`: Set/update entity permission for a role
- `get_entity_permissions()`: List all role permissions for an entity
- `get_access_violations()`: Query denied access attempts with filters
  - Time window filter (last N minutes, default 60)
  - Supports pagination and filtering by entity/user

### 4. API Endpoints

**File:** `backend/app/routers/permissions.py` (extended)

New endpoints:
- **PATCH** `/api/campaigns/{campaign_id}/entities/{entity_id}/permissions`
  - Set entity permission for a role
  - Requires OWNER/DM role
  - Returns: EntityPermissionRead

- **GET** `/api/campaigns/{campaign_id}/entities/{entity_id}/permissions`
  - List all role permissions for an entity
  - Returns: list[EntityPermissionRead]

- **GET** `/api/campaigns/{campaign_id}/access-violations`
  - Query denied access attempts
  - Query filters: entity_type, entity_id, user_id, minutes_ago
  - Returns: list[AccessViolationRead]
  - Pagination: limit (1-1000), offset (0+)

### 5. Automatic Filtering Middleware

**File:** `backend/app/middleware/entity_auth.py`

EntityAccessMiddleware:
- Intercepts all HTTP responses
- Extracts user_id from X-User-ID header or query param
- Extracts campaign_id from request path
- Gets user role from campaign permissions
- Redacts JSON response bodies for entity endpoints
- Applies redaction to list and detail responses
- Preserves original response for non-entity endpoints

**Behavior:**
- Shortcut: Only redacts list/detail responses, not nested objects in complex payloads
- Transparent: User gets filtered data without endpoint changes
- Safe: Never modifies responses that can't be parsed as JSON

### 6. Database Migration

**File:** `backend/alembic/versions/0009_entity_permissions.py`

Creates:
- `entity_permission` table (entity_id, role, permission)
- `access_violation` table (user_id, entity_id, action, timestamp)
- Indexes for campaign, entity, user, timestamp queries

## Schemas

**File:** `backend/app/schemas/entity_permission.py`

- **EntityPermissionSet**: Request body for setting permissions
- **EntityPermissionRead**: Response for permission queries
- **AccessViolationRead**: Response for violation queries

## Tests

**File:** `backend/tests/test_entity_access.py`

Coverage:
- Field redaction by role (VIEWER, DM, OWNER)
- Sensitive field redaction (npc.secrets, session.notes)
- Filter list by accessibility
- No modification for entities without sensitive fields

All 5 tests pass ✅

## Usage Examples

### Set entity permission for a role:
```bash
PATCH /api/campaigns/camp-1/entities/npc-1/permissions?entity_type=npc&set_by=user-1
{
  "role": "PLAYER",
  "permission": "VISIBLE"
}
```

### Get all role permissions for an entity:
```bash
GET /api/campaigns/camp-1/entities/npc-1/permissions
```

### Query access violations:
```bash
GET /api/campaigns/camp-1/access-violations?minutes_ago=60&user_id=user-1
```

## Permission Model

**Permission Levels:**
- `PUBLIC` - Anyone in campaign can read
- `VISIBLE` - Assigned roles can read (redaction applied)
- `EDITABLE` - Assigned roles can read and edit
- `OWNER_ONLY` - Only entity owner can access

**Role Hierarchy:**
- OWNER: Sees all fields, can edit, can manage permissions
- DM: Sees all fields, can edit, cannot manage entity permissions
- PLAYER: Sees redacted fields (sensitive: [REDACTED])
- VIEWER: Sees redacted fields (sensitive: [REDACTED])

## Key Design Decisions

1. **Minimal Scope:** No attribute encryption (Phase 10), no real-time updates (Phase 10), no dynamic capability inference (Phase 10)

2. **Reuse Existing Infrastructure:**
   - Permissions table follows same pattern as campaign permissions
   - AuditLog extended with AccessViolation for denied attempts
   - Uses existing permission_service for role checks

3. **Field Redaction Strategy:**
   - Simple list of sensitive fields per entity type
   - Only OWNER/DM bypass redaction (by design, not by field)
   - Redacted fields show `[REDACTED]` string for transparency

4. **Middleware vs. Router Approach:**
   - Middleware automatically applies to all entity endpoints
   - No router changes needed for redaction to work
   - Transparent filtering without endpoint bloat

5. **Access Violation Logging:**
   - Lightweight log of denied attempts
   - Used for detecting suspicious access patterns
   - Time-windowed queries (default 60 minutes)

## Verification

```bash
# Run entity access tests
pytest backend/tests/test_entity_access.py -v

# Verify imports
python -c "from app.services import entity_access, entity_permission_service; print('OK')"

# Check routes registered
curl -s http://localhost:8000/openapi.json | jq '.paths | keys[] | select(contains("entity") or contains("violation"))'
```

## Files Modified/Created

**Created:**
- backend/app/models/entity_permission.py
- backend/app/services/entity_access.py
- backend/app/services/entity_permission_service.py
- backend/app/schemas/entity_permission.py
- backend/app/middleware/entity_auth.py
- backend/alembic/versions/0009_entity_permissions.py
- backend/tests/test_entity_access.py

**Modified:**
- backend/app/main.py (added EntityAccessMiddleware)
- backend/app/routers/permissions.py (added 3 new endpoints)
- backend/alembic/env.py (registered new models)

## Next Steps

**Phase 10 (Future):**
- Attribute-level encryption for extra-sensitive fields
- Real-time permission updates via WebSocket
- Dynamic capability inference from role definitions
- Cascading permission inheritance for entity hierarchies
