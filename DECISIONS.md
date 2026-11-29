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

### Phase 8 (In Progress) — Release Pipeline & Distribution MVP
**Scope (minimal):** Setup for Tauri desktop packaging. Add versioning, build config, CI/CD skeleton for multi-platform builds.

**Why:** Desktop app via Tauri is natural next step (portable, offline, single-file install). Phase 8 sets up the build/release pipeline so builds happen automatically in CI (GitHub Actions). Desktop binary support ready when Rust toolchain available.

**Tasks:**
- [ ] Add version to package.json & tauri.conf.json template
- [ ] Create `.github/workflows/tauri-build.yml` (skeleton, Rust setup, desktop builds)
- [ ] Add `tauri.conf.json` with build config (source: web dist/, target: web/native)
- [ ] Update root `package.json` to add Tauri dev dependency (placeholder, CI will use Rust)
- [ ] Document: "To build desktop locally: install Rust, then `npm run tauri build`"
- [ ] Create release workflow (version tag → auto-build → draft release with installers)
- [ ] Commit Phase 8 MVP

**Result:** Next person with Rust installed can run builds immediately. CI/CD ready for multi-platform release automation.

---

## Questions for You (Answer These When You Return)

**Q1:** Combat tracker UX preference — live/interactive (initiative updates in real-time) or view-only (static encounter snapshot)?

**Q2:** Encounter generator rules — D&D 5e specific (uses CR, monster manual) or generic/pluggable (just lists available monsters/factions)?

**Q3:** Priority if time/scope requires cuts — Combat tracker or Encounter generator UI first? (Backend can be both, but which frontend to prioritize?)

---

## Notes for Tomorrow
- All code pushed to GitHub (pabfede/herramienta-dnd)
- Phase 2.1 may have quick-wins but depends on Q1
- Phase 3 scope depends on Q2
- If blocked on decisions, will pivot to other high-value work (Phase 4 prep, CI/CD, docs)
