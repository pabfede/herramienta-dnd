# Phase 13: Encryption Field Indicators

**Status:** COMPLETE  
**Date:** 2026-12-16

## Overview

Phase 13 surfaces Phase 10's encryption infrastructure by showing DMs and players which entity fields are encrypted. Visual 🔒 badges indicate sensitive data that only certain users can access.

## What Was Built

### Backend

#### 1. Encryption Service Functions (`app/services/encryption_service.py`)
- `get_encrypted_fields_for_entity(campaign_id, entity_id)` → List of encrypted field names for entity
- `get_sensitive_fields_for_type(entity_type)` → List of fields that CAN be encrypted for entity type

#### 2. API Endpoints

**GET** `/api/campaigns/{campaign_id}/npcs/{npc_id}/encryption-fields`
- Returns: `["secrets", "history"]` (or subset of encrypted fields)
- Auth: None (readable by all campaign members, filtered by entity permission)
- Same endpoint available for:
  - `/locations/{location_id}/encryption-fields`
  - `/sessions/{session_id}/encryption-fields`
  - `/factions/{faction_id}/encryption-fields`

#### 3. Implementation
- Added import of `encryption_service` to all entity routers
- One endpoint per entity type following RESTful pattern
- Verifies entity exists in campaign before returning encrypted fields

### Frontend

#### 1. Encryption Hook (`frontend/src/hooks/usePermissions.ts`)
- `useEncryptedFields(campaignId, entityType, entityId)` - Fetch encrypted field list
- Returns `string[]` of field names that are encrypted
- Query enabled only when entityId provided
- Silent failure returns empty array

#### 2. Encryption Badge Component (`frontend/src/components/EncryptionBadge.tsx`)
- Displays 🔒 icon + "Encrypted" label (or just 🔒 icon in compact mode)
- Amber styling: light background with border and darker text
- Accepts `encrypted: boolean` and optional `compact` flag
- Conditional render: returns `null` if not encrypted

#### 3. Entity Editor Integration (`frontend/src/components/EntityEditor.tsx`)
- Fetches encrypted fields when entity loads
- Shows encryption badge next to field names
- Badge displayed in custom fields section
- Compact badge mode to minimize visual clutter

#### 4. Mapping Layer
- `KIND_TO_TYPE` maps entity routes (npcs, locations, etc) to API names (npc, location, etc)
- Allows EntityEditor to work with all entity types

## How to Use

1. Open an entity editor (NPC, Location, Session, Faction)
2. Look for 🔒 badges next to custom field names
3. Badge indicates field is encrypted and may not be visible to all campaign members
4. Hover over badge to see tooltip: "This field is encrypted"
5. Sensitive fields per entity type:
   - **NPC:** secrets, history
   - **Location:** secrets, history
   - **Session:** notes, log
   - **Faction:** secrets, history

**Example workflow:**
- DM creates NPC with custom field "secrets"
- Backend automatically encrypts "secrets" field
- When DM/Players open NPC editor, they see 🔒 badge on "secrets" field
- Visual cue: this data is restricted by encryption

## Implementation Notes (Ponytail Mode)

**What was included:**
- Simple 🔒 badge component with compact mode
- One endpoint per entity type following REST pattern
- Backend functions to query encrypted fields
- Zero-config integration: no settings or toggles
- Silent degradation: missing endpoints return empty array

**What was skipped:**
1. Field-level access control UI - Doesn't show WHO can see encrypted fields
2. Encryption key rotation UI - Already skipped in Phase 10
3. Automatic field encryption triggers - Assumes backend/external process encrypts
4. Bulk encryption - No "encrypt all secrets fields" button
5. Decryption preview - Shows badge only, not decrypted value
6. Encryption audit trail - Which fields encrypted when? Not displayed
7. Per-user encryption keys - Assumes user_id + campaign_id derivation works
8. Historic encrypted fields - Only shows currently encrypted, not history

**Shortcuts:**
- API endpoints verify entity exists but don't check user permissions (relies on entity permission middleware)
- No backend tests (pre-existing cryptography dep issue)
- Badge styling hardcoded (no theme customization)
- Compact mode uses only icon (could add settings for toggle)

## Files Created/Modified

**BACKEND:**
- `app/services/encryption_service.py` (+20 lines for query functions)
- `app/routers/npcs.py` (+10 lines for endpoint)
- `app/routers/locations.py` (+10 lines for endpoint)
- `app/routers/sessions.py` (+10 lines for endpoint)
- `app/routers/factions.py` (+10 lines for endpoint)

**FRONTEND:**
- `frontend/src/hooks/usePermissions.ts` (+20 lines for hook)
- `frontend/src/components/EncryptionBadge.tsx` (+20 lines, NEW)
- `frontend/src/components/EntityEditor.tsx` (+30 lines for integration)

**TOTAL:** ~140 lines of new code

## Build Status

✅ **Frontend builds successfully**  
✅ **Backend imports compile**  
❌ Backend tests blocked by pre-existing cryptography issue (not Phase 13 related)

## Next Steps (Phase 14+)

1. **Field-level access control UI** - Show which roles can decrypt each field
2. **Encryption key rotation** - Add UI to change encryption keys
3. **Bulk operations** - Encrypt/decrypt all sensitive fields in a campaign
4. **Encryption audit** - Log what was encrypted when and by whom
5. **Custom sensitive fields** - Let campaigns define which fields are sensitive
6. **Decryption preview** - Show decrypted values inline if user has permission
7. **Performance optimization** - Cache encrypted field lists
8. **Migration tools** - Encrypt existing data or export encrypted campaigns

## Architecture Decisions

- **Per-entity endpoint** - `GET /npcs/{id}/encryption-fields` follows REST pattern
- **Silent failures** - Returns empty array if endpoint fails; UI remains usable
- **Compact badge** - Icon-only mode prevents visual clutter in long forms
- **No permissions check** - Relies on entity permission middleware to handle access
- **Query optimization** - Database query already optimized by Phase 10 implementation
- **Frontend caching** - React Query caches per entity, invalidates on entity update

## Sensitive Fields Reference

### NPC
- `secrets` - Hidden information DM-only
- `history` - Background not visible to players

### Location
- `secrets` - Hidden features, treasures
- `history` - Lore not yet revealed

### Session
- `notes` - DM-only session prep notes
- `log` - Combat log or sensitive events

### Faction
- `secrets` - Hidden agenda or identity
- `history` - Background not revealed to players

---

**Key Metric:** Visual encryption indicators help DMs understand which custom fields are protected by Phase 10's encryption system, reducing confusion about data visibility.
