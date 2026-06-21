# Tasks: Memory Distillation and Concept Formation

**Input**: Design documents from `specs/001-memory-distill-concepts/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Phase 1: Setup

**Purpose**: Configuration updates and dream-to-distill rename

- [X] T001 Add distillation config section to memory/knowledge/config.yaml (distillation.suggestion_threshold: 20, distillation.concepts_dir: concepts)
- [X] T002 [P] Create command descriptor memory/commands/distill.md (replace dream.md content with distill metadata)
- [X] T003 [P] Remove stub command memory/commands/dream.md
- [X] T004 [P] Remove stub skill directory memory/skills/dream/ (SKILL.md)

**Checkpoint**: Plugin references distill instead of dream. Config has distillation settings.

---

## Phase 2: Foundational (Distill Skill Shell)

**Purpose**: Create the distill skill structure with scanning and filtering, shared by US1 and US2

**CRITICAL**: This phase establishes the skill that both consolidation and concept formation build on

- [X] T005 Create memory/skills/distill/SKILL.md with skill frontmatter (name, version, description, allowed-tools) and the two-phase execution outline
- [X] T006 Implement Phase 1 scanning logic in SKILL.md: scan `~/.claude/projects/*/memory/*.md`, exclude MEMORY.md, filter by lifecycle status (include active/questioned, skip retired/revised), read config from knowledge/config.yaml for vault path
- [X] T007 Implement Phase 3 report and cleanup logic in SKILL.md: summary report output format (FR-013), `.last-distill` timestamp update, suggestion line removal from `~/.claude/MEMORY.md`

**Checkpoint**: Skill can scan corpus, filter memories, and output a report skeleton. No consolidation or concept logic yet.

---

## Phase 3: User Story 1 - Corpus Consolidation (Priority: P1) MVP

**Goal**: Distillation cleans up the memory corpus by merging duplicates, resolving contradictions, and compressing verbose entries.

**Independent Test**: Run `/memory:distill` on a corpus with known duplicates, contradictions, and verbose entries. Verify source memory files are updated and corpus is cleaner.

### Implementation for User Story 1

- [X] T008 [US1] Add duplicate detection logic to SKILL.md: identify memories with the same structural pattern expressed in different words, group by similarity
- [X] T009 [US1] Add automatic merge logic to SKILL.md: merge duplicate memories into the canonical one (richer description wins), mark duplicate as `revised` with `superseded-by` reference, update `last-validated`
- [X] T010 [US1] Add contradiction detection logic to SKILL.md: identify memories making opposing claims about the same subject, including cross-project contradictions
- [X] T011 [US1] Add sequential contradiction resolution to SKILL.md: present each contradiction one at a time with full context (both memories' project, type, body), wait for user resolution before presenting next, record resolution in report
- [X] T012 [US1] Add verbose entry compression logic to SKILL.md: identify memories that can be expressed more concisely, compress while preserving essential meaning, update `last-validated`
- [X] T013 [US1] Add edge case handling to SKILL.md: empty corpus ("no memories to distill"), lifecycle status precedence for contradictions (active > questioned), user declining all suggestions (report what was skipped)

**Checkpoint**: `/memory:distill` consolidates the corpus. Can be tested independently without concept formation.

---

## Phase 4: User Story 2 - Concept Formation (Priority: P1)

**Goal**: Distillation forms Hofstadter-inspired concepts from cross-project structural patterns after consolidation.

**Independent Test**: Run `/memory:distill` on a corpus with known cross-project patterns. Verify concept files are created with correct structure, source attribution, and relationship annotations.

### Implementation for User Story 2

- [X] T014 [US2] Add concept formation logic to SKILL.md Phase 2: analyze consolidated corpus for structural patterns recurring across 2+ projects with 3+ supporting memories
- [X] T015 [US2] Add existing concept detection to SKILL.md: read `concepts/` directory from configured output path, compare new patterns against existing concepts to avoid duplicates
- [X] T016 [US2] Add concept file creation to SKILL.md: create concept markdown files with frontmatter (name, description, type: concept, status: active, created, last-distilled, source-count, membership-count) and body sections (## Pattern, ## Membership, ## Related Concepts, ## Evolution)
- [X] T017 [US2] Add membership classification to SKILL.md: classify source memories as core (directly exemplifies pattern), related (shares pattern with variations), or peripheral (surface-level similarity only)
- [X] T018 [US2] Add concept relationship detection to SKILL.md: identify structural similarities between concepts, create wikilinks with context annotations describing when the relationship is strong
- [X] T019 [US2] Add concept lifecycle to SKILL.md: apply viability threshold (minimum 2 source memories), flag sub-threshold concepts as `questioned`, create concepts directory if it does not exist
- [X] T020 [US2] Add context-window overflow handling to SKILL.md: detect when corpus exceeds context capacity, fail gracefully with message suggesting subset run or waiting for semantic memory layer

**Checkpoint**: `/memory:distill` produces concept files. Full two-phase distillation works end-to-end.

---

## Phase 5: User Story 3 - Concept Evolution (Priority: P2)

**Goal**: Subsequent distillation runs correctly update existing concepts rather than creating duplicates.

**Independent Test**: Run `/memory:distill` twice with corpus changes between runs. Verify concept files are updated, not duplicated.

### Implementation for User Story 3

- [X] T021 [US3] Add concept update logic to SKILL.md: when an existing concept matches a detected pattern, update its membership list (add new members, remove invalid sources) instead of creating a new concept
- [X] T022 [US3] Add evolution tracking to SKILL.md: append entries to the concept's ## Evolution section recording date, action (strengthened/weakened/merged), and details of what changed
- [X] T023 [US3] Add concept merge detection to SKILL.md: identify when two concepts' memberships largely overlap, suggest merge to user, on approval create merged concept and mark original as `merged` with `superseded-by`
- [X] T024 [US3] Add lifecycle progression to SKILL.md: transition `questioned` concepts to `retired` if still below viability threshold after next distillation run, transition `retired` concepts back to `active` if new supporting evidence appears
- [X] T025 [US3] Update frontmatter on evolution: update `last-distilled`, `source-count`, `membership-count` fields when concept is modified

**Checkpoint**: Concepts evolve across runs. Lifecycle governance works.

---

## Phase 6: User Story 4 - Distillation Suggestion (Priority: P3)

**Goal**: The SessionEnd hook suggests distillation when the corpus has grown significantly.

**Independent Test**: Simulate corpus growth past threshold. Verify suggestion appears in `~/.claude/MEMORY.md` and is removed after distillation.

### Implementation for User Story 4

- [X] T026 [US4] Add `check_distillation_needed()` function to memory/scripts/sync-memory-to-obsidian.sh: count files newer than `.last-distill`, read threshold from config.yaml, compare
- [X] T027 [US4] Add `write_distill_suggestion()` function to memory/scripts/sync-memory-to-obsidian.sh: create `~/.claude/MEMORY.md` if absent, append/update suggestion line (idempotent, no duplicates), format: `- [Distillation suggested](memory-distill-suggestion.md) — {count} new memories since last run ({date})`
- [X] T028 [US4] Integrate distillation check into main() in memory/scripts/sync-memory-to-obsidian.sh: call after sync completes, before lock release
- [X] T029 [US4] Add suggestion removal to distill SKILL.md report phase: after successful distillation, remove the suggestion line from `~/.claude/MEMORY.md` using sed/awk via Bash

**Checkpoint**: Distillation suggestion lifecycle works end-to-end.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: MOC integration and cleanup

- [X] T030 [P] Update `generate_moc()` in memory/scripts/sync-memory-to-obsidian.sh: add `## Concepts` section, scan concepts/ directory, list each concept with source-count, membership-count, and status badges
- [X] T031 [P] Update memory/.claude-plugin/plugin.json: bump version to 0.2.0
- [X] T032 Update Makefile install target: remove reference to dream command if any remain
- [X] T033 Update README.md: document `/memory:distill` command, concept artifacts, and suggestion mechanism

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies, start immediately
- **Foundational (Phase 2)**: Depends on T002 (distill command exists)
- **US1 Consolidation (Phase 3)**: Depends on Phase 2 (skill shell exists)
- **US2 Concept Formation (Phase 4)**: Depends on Phase 2 (skill shell exists). Can run in parallel with US1 but logically builds on consolidation output.
- **US3 Concept Evolution (Phase 5)**: Depends on Phase 4 (concept creation exists)
- **US4 Suggestion (Phase 6)**: Depends on Phase 2 (`.last-distill` referenced). Can run in parallel with US1-US3.
- **Polish (Phase 7)**: Depends on all user stories complete

### User Story Dependencies

- **US1 (P1)**: After Phase 2. No dependencies on other stories.
- **US2 (P1)**: After Phase 2. Logically follows US1 (consolidation before concept formation) but can be implemented independently.
- **US3 (P2)**: After US2 (needs concept files to exist for evolution).
- **US4 (P3)**: After Phase 2. Independent of US1-US3.

### Parallel Opportunities

- T002, T003, T004 in Phase 1 can all run in parallel
- T030, T031 in Phase 7 can run in parallel
- US4 (Phase 6) can run in parallel with US1/US2/US3 (modifies different files: sync hook vs SKILL.md)

---

## Implementation Strategy

### MVP First (US1 Only)

1. Complete Phase 1: Setup (rename, config)
2. Complete Phase 2: Foundational (skill shell)
3. Complete Phase 3: US1 Consolidation
4. **STOP and VALIDATE**: Run `/memory:distill` on real corpus, verify consolidation works
5. This delivers standalone value even without concepts

### Incremental Delivery

1. Setup + Foundational -> Skill structure ready
2. Add US1 (Consolidation) -> Test independently -> First useful distillation
3. Add US2 (Concept Formation) -> Test independently -> Full two-phase distillation
4. Add US3 (Evolution) -> Test independently -> Concepts evolve across runs
5. Add US4 (Suggestion) -> Test independently -> Automatic corpus growth detection
6. Polish -> MOC, docs, version bump

---

## Notes

- All SKILL.md tasks modify the same file (`memory/skills/distill/SKILL.md`). Within a phase, tasks are sequential (each builds on the previous section of the skill). Across phases, the [P] marker is only used for tasks modifying different files.
- Memory file modifications during consolidation (T009, T012) must use `sed`/`awk` via Bash since CC restricts Write/Edit to the current project scope, but memory files live across all project directories under `~/.claude/projects/`.
- The sync hook modifications (T026-T028) must preserve existing lock/sync behavior. Test in isolation.
