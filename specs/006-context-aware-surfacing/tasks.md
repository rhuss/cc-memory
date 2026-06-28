# Tasks: Context-Aware Knowledge Surfacing

**Input**: Design documents from `specs/006-context-aware-surfacing/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Phase 1: Setup (Configuration)

**Purpose**: Add configuration entries and frontmatter parsing support for contexts

- [ ] T001 Add `contexts` section to `memory/knowledge/config.yaml` with vocabulary list, skill_mapping dictionary, max_tags_per_memory (8), and max_tags_per_entry (5)
- [ ] T002 Add `read_contexts_config()` function to `memory/scripts/sync-memory-to-obsidian.sh` that reads vocabulary, skill_mapping, and max values from config.yaml with env var overrides (CONTEXTS_MAX_TAGS_PER_MEMORY, CONTEXTS_MAX_TAGS_PER_ENTRY)

---

## Phase 2: Foundational (Context Parsing Infrastructure)

**Purpose**: Add frontmatter parsing for `contexts` field — prerequisite for all user stories

**CRITICAL**: No user story work can begin until this phase is complete

- [ ] T003 Extend `parse_frontmatter_field()` in `memory/scripts/sync-memory-to-obsidian.sh` to support parsing YAML list fields (currently only handles scalar values). Add a `parse_frontmatter_list()` function that returns newline-separated list items for a given field name
- [ ] T004 [P] Extend `transform_frontmatter()` in `memory/scripts/sync-memory-to-obsidian.sh` to parse and output the `contexts` list field in Obsidian frontmatter format (YAML list under `contexts:` key)
- [ ] T005 [P] Add `update_contexts_field()` function to `memory/scripts/sync-memory-to-obsidian.sh` that uses awk to add or append a tag to the `contexts` YAML list in a memory file's frontmatter, maintaining deduplication and respecting the max_tags_per_memory cap (evict oldest entry on overflow). If frontmatter is malformed, skip the file with a warning and preserve the original content (EH-002). If the write fails (e.g., permissions), skip and continue (EH-004)

**Checkpoint**: Foundation ready — user story implementation can begin

---

## Phase 3: User Story 1 - Context Hints in Knowledge Entries (Priority: P1)

**Goal**: Knowledge entries in MEMORY.md include parenthetical context hints derived from concept/insight `contexts` fields

**Independent Test**: After sync, a concept with `contexts: [debugging, reviewing]` produces a knowledge entry ending with `(when: debugging, reviewing)`

- [ ] T006 [US1] Modify `build_knowledge_entries()` in `memory/scripts/sync-memory-to-obsidian.sh` to parse the `contexts` field from concept frontmatter using `parse_frontmatter_list()`, sort alphabetically, limit to max_tags_per_entry, and append `(when: tag1, tag2)` to the knowledge entry line when non-empty
- [ ] T007 [US1] Extend the insight-processing loop within `build_knowledge_entries()` in `memory/scripts/sync-memory-to-obsidian.sh` to also parse `contexts` from insight frontmatter and append the same `(when: ...)` format to insight knowledge entries

**Checkpoint**: Knowledge entries now show context hints. Manually add `contexts` to a concept file and run sync to verify.

---

## Phase 4: User Story 3 - Context Tags on Individual Memories (Priority: P3, but implements before US2 because US2 depends on this data)

**Goal**: Individual memory files accumulate context tags based on session activity types

**Independent Test**: After sync in a session that invoked `blog:write`, referenced memories gain `contexts: [writing]`

- [ ] T008 [US3] Add `detect_activity_type()` function to `memory/scripts/sync-memory-to-obsidian.sh` that reads skill invocation patterns from the session context (environment variables, invoked skill names if available) and maps them to activity types using the skill_mapping from config.yaml. Return the matched activity type or empty string if none detected. If transcript is unavailable or cannot be parsed, return empty string without error (EH-001). If config.yaml lacks a `contexts` section, use hardcoded default vocabulary and empty skill mapping (EH-003)
- [ ] T009 [US3] Add `tag_memory_contexts()` function to `memory/scripts/sync-memory-to-obsidian.sh` that calls `detect_activity_type()`, and for each memory that was activation-tracked (within the `track_activation()` loop), calls `update_contexts_field()` with the detected activity type. Skip tagging if activity type is empty or "general"
- [ ] T010 [US3] Integrate `tag_memory_contexts()` into the main sync flow in `memory/scripts/sync-memory-to-obsidian.sh`, calling it after `track_activation()` in the main execution block (around line 1262)

**Checkpoint**: Memory files accumulate context tags across sessions. Run sync after different skill invocations to verify tag accumulation.

---

## Phase 5: User Story 2 - Context Derivation in Distill (Priority: P2)

**Goal**: Distill aggregates member memory contexts into concept-level context tags

**Independent Test**: After distill, a concept whose members have `contexts: [debugging, debugging, reviewing]` across 3 members gains `contexts: [debugging]` (frequency ≥2)

- [ ] T011 [US2] Add context aggregation instructions to Phase 2 of `memory/skills/distill/SKILL.md`: after determining concept membership in Steps 2.3 (Create) and 2.6 (Evolution), collect `contexts` from all member memory files, count tag frequencies, keep tags appearing in ≥2 members (or all tags for concepts with <3 members), merge with existing manually-set concept contexts, and write the resulting list to concept frontmatter. If a member memory has conflicting or unparseable `contexts`, skip that member's contexts and report the issue (EH-005)
- [ ] T012 [US2] Add context preservation instructions to Step 2.6 (Concept Evolution) in `memory/skills/distill/SKILL.md`: when updating an existing concept, read existing `contexts`, merge with newly aggregated tags (union, no duplicates), and write back. Manual entries are never removed by aggregation

**Checkpoint**: Distill produces concepts with context tags derived from member memories.

---

## Phase 6: User Story 4 - Insight Context Hints (Priority: P3)

**Goal**: Insight files with `contexts` produce knowledge entries with context hints

**Independent Test**: An insight with `contexts: [architecture]` produces a knowledge entry with `(when: architecture)`

This is already covered by T007 (insight processing in `build_knowledge_entries()`). No additional tasks needed — T007 handles both concepts and insights.

**Checkpoint**: Insight knowledge entries show context hints. Manually add `contexts` to an insight file and run sync to verify.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Documentation and version bump

- [ ] T013 [P] Update README.md to document the context-aware surfacing feature: describe context hints in Knowledge entries, the controlled vocabulary, config options, and how context tags accumulate
- [ ] T014 [P] Bump version in `memory/.claude-plugin/plugin.json`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 completion — BLOCKS all user stories
- **US1 (Phase 3)**: Depends on Phase 2 — can start immediately after
- **US3 (Phase 4)**: Depends on Phase 2 — can run in parallel with US1 (different functions)
- **US2 (Phase 5)**: Depends on Phase 4 completion (needs memory-level context data to aggregate)
- **US4 (Phase 6)**: Already covered by US1 tasks (T007)
- **Polish (Phase 7)**: Depends on all user stories complete

### User Story Dependencies

- **US1 (Context Hints)**: Depends only on foundational parsing — no other story dependencies
- **US3 (Memory Tagging)**: Depends only on foundational parsing — no other story dependencies
- **US2 (Distill Aggregation)**: Depends on US3 (needs memory-level context data to exist)
- **US4 (Insight Hints)**: Subsumed by US1

### Within Each User Story

- Config parsing before detection functions
- Detection functions before integration into sync flow
- Sync integration before distill updates

### Parallel Opportunities

- T004 and T005 can run in parallel (different functions, no dependencies)
- US1 (Phase 3) and US3 (Phase 4) can run in parallel after Phase 2
- T013 and T014 can run in parallel

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (config entries)
2. Complete Phase 2: Foundational (parsing infrastructure)
3. Complete Phase 3: User Story 1 (knowledge entry hints)
4. **STOP and VALIDATE**: Manually add `contexts` to a concept file and verify sync produces hints
5. This delivers immediate value — Claude can see context hints on next session start

### Incremental Delivery

1. Setup + Foundational → Parsing infrastructure ready
2. Add US1 (hints) → Validate manually → Concepts show hints in MEMORY.md
3. Add US3 (tagging) → Validate across sessions → Memories accumulate tags automatically
4. Add US2 (aggregation) → Run distill → Concepts get auto-derived contexts from member data
5. Polish → Documentation complete

---

## Notes

- [P] tasks = different files/functions, no dependencies
- [Story] label maps task to specific user story for traceability
- US4 is subsumed by US1 (T007 handles both concepts and insights)
- US3 is implemented before US2 despite lower priority because US2 depends on memory-level context data
- No test tasks generated (not requested in spec)
- Commit after each task or logical group
