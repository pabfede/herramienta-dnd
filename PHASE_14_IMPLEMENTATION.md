# Phase 14: Batch Preset Apply

**Status:** COMPLETE  
**Date:** 2026-12-16

## Overview

Phase 14 adds batch operations to capability presets. DMs can now apply one preset to multiple roles at once instead of repeating the action for each role.

## What Was Built

### Backend

#### 1. Batch Apply Endpoint

**POST** `/api/campaigns/{campaign_id}/capability-presets/apply-batch`
- **Query params:**
  - `preset_name` - Name of preset to apply
  - `roles` - Comma-separated role names (e.g., "observer, contributor, moderator")
  - `applied_by` - User ID applying the preset
- **Auth:** OWNER role with `manage_capabilities` permission
- **Returns:** 
  ```json
  {
    "message": "Applied preset 'observer' to 2/3 roles",
    "preset_name": "observer",
    "roles_count": 3,
    "results": [
      {"role": "observer", "status": "applied"},
      {"role": "co-dm", "status": "applied"},
      {"role": "watcher", "status": "error", "error": "..."}
    ]
  }
  ```

#### 2. Implementation Details
- Parses comma-separated roles, trims whitespace
- Applies preset to each role independently
- Returns individual status for each role (applied/error)
- No transaction: partial success is acceptable
- Authentication check per request (same as single apply)

### Frontend

#### 1. New Hook (`useApplyPresetBatch`)
- Accepts `preset_name`, `roles` (comma-separated), `applied_by`
- Returns promise with results array
- Invalidates roleCapabilities queries on success
- URL-encodes roles parameter for safety

#### 2. UI Changes (`PermissionsPanel`)
- **Batch mode toggle:** Checkbox at top of preset section
- **Single mode:** Role name input (existing)
- **Batch mode:** Textarea for comma-separated role names
- **Result display:** Shows individual status for each role after apply
- **Button text updates:** Dynamically shows count ("Apply to 3 role(s)")
- **Results auto-clear:** Disappears after 5 seconds

#### 3. User Flow
1. Enable "Batch mode" checkbox
2. Select preset from dropdown
3. Enter role names (comma-separated)
4. Click "Apply to N role(s)"
5. See real-time results for each role
6. Results auto-clear after 5 seconds

## How to Use

**Single role (existing):**
1. Leave "Batch mode" unchecked
2. Select preset
3. Enter single role name
4. Click "Apply Preset"

**Multiple roles (new):**
1. Check "Batch mode"
2. Select preset
3. Enter role names: `observer, contributor, moderator, co-dm`
4. Click "Apply to 4 role(s)"
5. See results: ✓/✗ for each role

**Example batch input:**
```
observer
watcher
contributor
moderator
co-dm
```

## Implementation Notes (Ponytail Mode)

**What was included:**
- Simple comma-separated input
- Per-role status feedback
- Auto-clearing results after 5s
- Real-time role count in button
- Error handling per role (doesn't stop on first error)

**What was skipped:**
1. Role validation - Doesn't check if roles are valid before applying
2. Preset validation UI - No preview before applying
3. Undo/batch revert - No "revert to previous state" for batch
4. Partial rollback - If 2/3 fail, doesn't roll back successful ones
5. Progress bar - No visual progress during batch apply
6. Bulk delete - No "remove preset from multiple roles"
7. Conditional batch - No "apply only to roles starting with X"
8. Batch templates - No save batch configurations for reuse

**Shortcuts:**
- Results timeout hardcoded to 5s (could be setting)
- No persistence of batch history (can't see what was applied when)
- Error messages from backend passed through as-is (no translation)
- No duplicate role detection (applying same preset to same role twice works)

## Files Modified

**BACKEND:**
- `app/routers/permissions.py` (+40 lines for batch endpoint)

**FRONTEND:**
- `frontend/src/hooks/usePermissions.ts` (+25 lines for batch hook)
- `frontend/src/components/PermissionsPanel.tsx` (+80 lines for batch UI)

**TOTAL:** ~145 lines of new code

## Build Status

✅ **Frontend builds successfully**  
✅ **Backend imports compile**

## Example Workflow

**Scenario:** New player joins campaign, need to set up multiple contributor roles for friends.

**Old way (3 clicks × 4 friends = 12 clicks):**
1. Single mode
2. Select "contributor"
3. Type "friend1" → Apply
4. Type "friend2" → Apply
5. Type "friend3" → Apply
6. Type "friend4" → Apply

**New way (3 clicks total):**
1. Enable batch mode
2. Select "contributor"
3. Type "friend1, friend2, friend3, friend4" → Apply

**Reduction:** 12 clicks → 3 clicks (75% less interaction)

## API Contract

```
POST /api/campaigns/{campaign_id}/capability-presets/apply-batch
Query:
  preset_name: string (required)
  roles: string (required, comma-separated)
  applied_by: string (required)

Response 200:
{
  "message": string,
  "preset_name": string,
  "roles_count": int,
  "results": [
    {
      "role": string,
      "status": "applied" | "error",
      "error"?: string
    }
  ]
}

Response 400:
- Unknown preset
- No roles provided
- Empty roles string

Response 403:
- Permission denied: not OWNER
- Permission denied: no manage_capabilities
```

## Next Steps (Phase 15+)

1. **Role validation UI** - Warn if applying to nonexistent roles
2. **Batch presets** - Save configurations: "observer-team" = observer,watcher,recorder
3. **Undo button** - Revert last batch apply
4. **Partial rollback** - On failure, rollback successful applies
5. **Progress UI** - Visual feedback during batch apply
6. **Bulk delete** - Remove preset from multiple roles
7. **Conditional batch** - Apply to roles matching pattern
8. **Batch history** - Log of past batch applies

---

**Key Metric:** 75% reduction in clicks for DMs setting up multiple roles with the same preset.
