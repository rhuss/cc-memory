# Tasks: Memory Activation & Provenance

**Input**: Design documents from `specs/004-activation-provenance/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Phase 1: Setup (Configuration)

**Purpose**: Add configuration entries and prepare the frontmatter update infrastructure

- [x] T001 Add activation staleness thresholds to `memory/knowledge/config.yaml` (`inactive_no_refs_threshold_days: 60`, `active_protection_days: 30`)

---

## Phase 2: Foundational (Frontmatter Update Utility)

**Purpose**: Core function to update activation fields in memory frontmatter, used by all user stories

- [x] T002 Add `update_activation_fields()` function to `memory/scripts/sync-memory-to-obsidian.sh` that uses awk to add or update `referenced-count` and `last-referenced` fields in a memory file's frontmatter, preserving all other fields unchanged

**Checkpoint**: Activation field update infrastructure ready

---

## Phase 3: User Story 1 - Memory Usage Tracking (Priority: P1)

**Goal**: Automatically track which memories were in working context during a session and update their activation fields

**Independent Test**: Run a session in a project that has memories, then verify `referenced-count` and `last-referenced` appear in those memory files after the sync hook runs

- [x] T003 [US1] Add `track_activation()` function to `memory/scripts/sync-memory-to-obsidian.sh` that identifies which project the current session ran in by scanning all project memory directories, marks all memories in each active project directory as "referenced" for this session (the simplified v1 approach from research.md R4), and calls `update_activation_fields()` for each
- [x] T004 [US1] Add `detect_active_projects()` helper function to `memory/scripts/sync-memory-to-obsidian.sh` that determines which projects had sessions since last sync by comparing memory file modification times against the `.last-sync` timestamp
- [x] T005 [US1] Call `track_activation()` from `main()` in `memory/scripts/sync-memory-to-obsidian.sh`, after `find_changed_files()` but before `sync_file()` loop, so activation fields are updated before files are synced to Obsidian
- [x] T006 [US1] Update `parse_frontmatter()` (around line 230) in `memory/scripts/sync-memory-to-obsidian.sh` to read and pass through `referenced-count` and `last-referenced` fields during sync to Obsidian

---

## Phase 4: User Story 2 - Activation-Aware Staleness Detection (Priority: P2)

**Goal**: Make the staleness detector protect active memories and flag unused ones earlier

**Independent Test**: Create two test memory files: one with `referenced-count: 10` and `last-referenced` today (should not be flagged regardless of age), one with no activation fields and `last-validated` 65 days ago (should be flagged). Run the staleness check and verify correct behavior.

- [x] T007 [US2] Add `read_config_staleness_field()` helper to `memory/scripts/sync-memory-to-obsidian.sh` that reads `inactive_no_refs_threshold_days` and `active_protection_days` from `config.yaml` with env var overrides (`STALENESS_INACTIVE_NO_REFS_DAYS`, `STALENESS_ACTIVE_PROTECTION_DAYS`)
- [x] T008 [US2] Modify `check_staleness()` in `memory/scripts/sync-memory-to-obsidian.sh` to also parse `referenced-count` and `last-referenced` from frontmatter alongside existing `status` and `last-validated`
- [x] T009 [US2] Update the staleness decision logic in `check_staleness()` in `memory/scripts/sync-memory-to-obsidian.sh` to implement the four-tier decision matrix from data-model.md: protect active memories (last-referenced within 30 days), flag zero-ref memories at 60 days, apply standard 90-day threshold for inactive-with-refs, and fall back to age-only for legacy memories

---

## Phase 5: User Story 3 - Activation Data in Distillation (Priority: P3)

**Goal**: Make distill read activation data and use it to prioritize concept candidates

**Independent Test**: After several sessions across different projects, run `/memory:distill` and verify the output mentions activation-informed prioritization for high-activity memories

- [x] T010 [P] [US3] Update Step 1.1 (Scan the Corpus) in `memory/skills/distill/SKILL.md` to also parse `referenced-count` and `last-referenced` from each memory's frontmatter
- [x] T011 [P] [US3] Add a "High-Activation Candidates" pre-scan instruction to Phase 2 (Concept Formation) in `memory/skills/distill/SKILL.md` that identifies memories with `referenced-count >= 5` appearing across 3+ project directories and presents them first to the LLM as priority concept candidates

---

## Phase 6: User Story 4 - Session Provenance (Priority: P3)

**Goal**: Ensure session origin is preserved for all memories

**Independent Test**: Check that existing CC-created memories have `originSessionId` in their metadata (already present) and document the provenance field in the data model

- [x] T012 [P] [US4] Verify that existing `originSessionId` in `metadata` section is preserved during all frontmatter modifications by `update_activation_fields()` and `flag_memory_questioned()` in `memory/scripts/sync-memory-to-obsidian.sh` (no code change needed if awk preserves unmatched fields, otherwise fix)

---

## Phase 7: Polish & Documentation

**Purpose**: Update documentation and config to reflect the new activation feature

- [x] T013 [P] Update `README.md` with activation tracking description: what fields are added, how staleness detection uses them, and how distill benefits from activation data
- [x] T014 [P] Add activation field documentation to the `memory/knowledge/config.yaml` comments explaining the new `inactive_no_refs_threshold_days` and `active_protection_days` entries

---

## Dependencies

```
T001 (config) → T007 (staleness reads config)
T002 (update utility) → T003 (tracking uses it), T008 (staleness reads fields)
T003-T006 (US1: tracking) → T007-T009 (US2: staleness uses tracking data)
T003-T006 (US1: tracking) → T010-T011 (US3: distill uses tracking data)
T012 (US4: provenance) → independent, can run in parallel with US1-US3
T013-T014 (docs) → after all implementation tasks
```

## Implementation Strategy

**MVP**: Phase 1 + Phase 2 + Phase 3 (T001-T006). Delivers activation tracking. Users see `referenced-count` and `last-referenced` appearing in their memory files after sessions. All other features build on this data.

**Incremental delivery**:
1. T001-T006: Activation tracking works (data collection)
2. T007-T009: Staleness detection uses activation data (consumer 1)
3. T010-T011: Distill uses activation data (consumer 2)
4. T012: Provenance verification (validation)
5. T013-T014: Documentation (polish)

**Parallel opportunities**: T010-T011 (distill) and T012 (provenance) can run in parallel after US1 completes. T013-T014 (docs) can run in parallel with each other.
