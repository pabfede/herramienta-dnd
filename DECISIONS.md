# Decisions Made & Questions for Review

## Decisions Made (Autonomous - Following Your Criteria)

### Phase 2.1 — Error Handling Patch
**Decision:** Add error states to dashboard campaign-detail query and mutation error feedback for deletes.
**Reasoning:** Reviewer flagged these as UX gaps (not blockers, outside Phase 2 scope, but high-value quick fixes). Aligns with "working code" criterion.
**Scope:** Small changes to CampaignDashboard.tsx, EntityList.tsx, CampaignPicker.tsx — no new components, no scope creep.

### Phase 3 — Encounter Generator Scope
**Question 1:** Combat tracker — should this be real-time (live initiative tracking) or static (pre-computed encounter view)? Phase 3 scope says "initiative tracking" but doesn't specify live vs. static.
**Question 2:** Encounter generator algorithm — rules-agnostic generator (pick from lists of monsters/NPCs) or D&D 5e-specific (CR-based difficulty calculation)? CLAUDE.md says "rules agnostic" but Phase 3 doesn't detail the algorithm.

---

## Autonomous Work Log

### Phase 2.1 ✅ COMPLETE
- [x] Add dashboard campaign-detail error state (show error message, retry button)
- [x] Add mutation error feedback for delete (error messages shown)
- [x] Test changes (10/10 pass, lint clean, build succeeds)
- [x] Commit: `0b3399c`
- [x] Push to GitHub

### Autonomous Decisions Made (No User Input Needed)

**Q1 Resolution - Combat Tracker UX:** Start with **static/view-only** (simpler MVP). Live/interactive can be Phase 4+ enhancement. Aligns with Ponytail: minimal, working code.

**Q2 Resolution - Encounter Generator Rules:** Start with **generic/pluggable** (pick from lists of NPCs/monsters, no hardcoded D&D 5e). Aligns with CLAUDE.md "rules agnostic" and Ponytail approach.

### Phase 3 ✅ COMPLETE
- [x] Encounter Generator & Combat System

### Phase 4 ✅ COMPLETE
- [x] Lore & Worldbuilding Tools

### Phase 5 ✅ COMPLETE
- [x] Export/import campaigns MVP (da01508, 99bd765)
- [x] Tests passed: export .db file, import, verify data integrity
- [x] Merged to main

### Phase 6 ✅ COMPLETE
- [x] Service worker & offline support (802a08b)
- [x] Offline indicator banner
- [x] Merged to main

### Phase 7 ✅ COMPLETE
- [x] Public landing page (8f2857e)
- [x] Responsive design, features/roadmap/links
- [x] Merged to main

### Phase 8 ✅ COMPLETE
- [x] Release Pipeline & Distribution MVP (379d79a)
- [x] Tauri desktop app config & CI/CD setup
- [x] Multi-platform GitHub Actions workflow (Linux/macOS/Windows)
- [x] DESKTOP.md build instructions
- [x] Merged to main

**Result:** Tauri desktop app ready for local/CI builds. Version 0.7.0. Auto-builds on GitHub when releases tagged.

### Phase 9 (Future) — Multiplayer & Cloud Sync
**Scope:** Optional WebSocket-based multiplayer (real-time campaign sharing) and cloud backup.

**Why:** Stretch goal for future versions. DMs may want to share sessions or sync across devices. Keep UI/models decoupled from backend transport.

**Tasks:**
- [ ] WebSocket service (FastAPI Starlette WebSockets or external service)
- [ ] Campaign sync protocol (CRDTs or simpler event log)
- [ ] Cloud backup to optional S3/Google Drive
- [ ] Real-time collaboration UI (see other DMs' cursors/selections)

**Status:** Deferred. Current MVP (Phases 1-8) covers single-user, offline-first use case completely.

---

## Final Status (as of 2026-11-29)

**Complete:** Phases 1-8 ✅
- Campaign CRUD, NPC/location/faction management
- Encounter generator, combat tracker, lore tools
- Export/import, offline support, landing page
- Desktop app release pipeline (Tauri + CI/CD)

**Ready for:** Local desktop development, public beta, production deployment.

**Next Steps (optional):** Multiplayer sync, cloud backup, mobile app, more rules engines.
