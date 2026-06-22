# Tasks: Knowledge Surfacing in Sessions

**Input**: Design documents from `specs/002-knowledge-surfacing/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2)
- Include exact file paths in descriptions

## Phase 1: Foundational

**Purpose**: Core knowledge index writer function in the sync script

- [x] T001 [P] Add `parse_concept_membership()` function to extract project names from concept membership sections in `memory/scripts/sync-memory-to-obsidian.sh`
- [x] T002 [P] Add `parse_insight_projects()` function to extract source-projects from insight frontmatter in `memory/scripts/sync-memory-to-obsidian.sh`
- [x] T003 Add `build_knowledge_entries()` function that scans concepts and insights directories, calls T001/T002 parsers, and builds a project-to-entries mapping in `memory/scripts/sync-memory-to-obsidian.sh`

**Checkpoint**: Parser functions exist and can extract project names from knowledge files

---

## Phase 2: User Story 1 - Knowledge Index in MEMORY.md (Priority: P1) MVP

**Goal**: Distillation writes a `## Knowledge` section to each relevant project's MEMORY.md

**Independent Test**: Run `/memory:distill` on a corpus with concepts. Verify each participating project's MEMORY.md has a `## Knowledge` section with correct entries.

### Implementation for User Story 1

- [x] T004 [US1] Add `write_knowledge_section()` function that takes a project directory and list of entries, replaces the `## Knowledge` section in that project's MEMORY.md (create MEMORY.md if missing) in `memory/scripts/sync-memory-to-obsidian.sh`
- [x] T005 [US1] Add `refresh_all_knowledge_indexes()` function that calls `build_knowledge_entries()` then `write_knowledge_section()` for each project in `memory/scripts/sync-memory-to-obsidian.sh`
- [x] T006 [US1] Add Phase 3 Step 3.4 to `memory/skills/distill/SKILL.md` instructing distill to call `refresh_all_knowledge_indexes` via the sync script after concept formation completes
- [x] T007 [US1] Verify knowledge index is written correctly by running `/memory:distill` on the existing corpus with the two concepts created in spec 001 (verify-before-act, search-before-create)

**Checkpoint**: After distillation, relevant projects' MEMORY.md files contain `## Knowledge` entries

---

## Phase 3: User Story 2 - Autonomous Consolidation at SessionEnd (Priority: P1)

**Goal**: The SessionEnd sync hook refreshes the knowledge index on every run

**Independent Test**: Add a concept file manually, run the sync hook, verify the knowledge entry appears in the relevant project's MEMORY.md.

### Implementation for User Story 2

- [x] T008 [US2] Add call to `refresh_all_knowledge_indexes` in the sync script's `main()` function, after `check_distillation_needed`, in `memory/scripts/sync-memory-to-obsidian.sh`
- [x] T009 [US2] Ensure `refresh_all_knowledge_indexes` runs even when `changed_files` is empty (same fix pattern as the distillation suggestion bug from spec 001)
- [x] T010 [US2] Verify autonomous refresh by running the sync script directly and checking MEMORY.md updates

**Checkpoint**: SessionEnd hook keeps knowledge indexes current without manual distillation

---

## Phase 4: User Story 3 - Unified Knowledge Types (Priority: P2)

**Goal**: Concepts and insights appear in the same `## Knowledge` section

**Independent Test**: Create one concept and one insight referencing the same project. Run refresh. Verify both appear under a single heading.

### Implementation for User Story 3

- [x] T011 [US3] Ensure `build_knowledge_entries()` processes both concepts directory and insights directory, merging results into the same project-to-entries map in `memory/scripts/sync-memory-to-obsidian.sh`
- [x] T012 [US3] Verify that a project with both a concept and an insight gets a single `## Knowledge` section with both entries (not separate sections per type)

**Checkpoint**: Mixed knowledge types surface through one unified section

---

## Phase 5: User Story 4 - Project-Relevance Filtering (Priority: P2)

**Goal**: Only project-relevant entries appear in each MEMORY.md

**Independent Test**: With 5 concepts (3 for project A, 2 for project B), verify project A has exactly 3 entries.

### Implementation for User Story 4

- [x] T013 [US4] Verify `build_knowledge_entries()` correctly maps entries using `extract_project_name()` matching against concept membership project names in `memory/scripts/sync-memory-to-obsidian.sh`
- [x] T014 [US4] Verify that projects with no matching knowledge files get no `## Knowledge` section (or existing section is removed)

**Checkpoint**: Each project sees only its relevant knowledge entries

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Documentation and deployment

- [x] T015 [P] Update README.md with knowledge surfacing section: how the `## Knowledge` section works, when it's written (distill + SessionEnd), what entries look like
- [x] T016 [P] Update CLAUDE.md plugin instructions to mention the `## Knowledge` section behavior
- [ ] T017 Deploy updated sync script via `make reinstall`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Foundational)**: No dependencies, start immediately
- **Phase 2 (US1 - Knowledge Index)**: Depends on Phase 1 (parser functions)
- **Phase 3 (US2 - Autonomous Refresh)**: Depends on Phase 2 (refresh function exists)
- **Phase 4 (US3 - Unified Types)**: Depends on Phase 1 (both parsers exist). Can run in parallel with Phase 2.
- **Phase 5 (US4 - Filtering)**: Depends on Phase 2 (refresh function exists). Mostly verification.
- **Phase 6 (Polish)**: Depends on all user stories complete

### Parallel Opportunities

- T001 and T002 can run in parallel (different parser functions, no shared code)
- T015 and T016 can run in parallel (different files)
- US3 verification (Phase 4) can start as soon as Phase 1 is complete
- US4 verification (Phase 5) can start as soon as Phase 2 is complete

---

## Implementation Strategy

### MVP First (User Stories 1 + 2)

1. Complete Phase 1: Parser functions
2. Complete Phase 2: Knowledge index via distill
3. Complete Phase 3: Autonomous refresh via SessionEnd
4. **STOP and VALIDATE**: Run distill, then run sync, verify MEMORY.md files
5. Deploy with `make reinstall`

### Incremental Delivery

1. Parsers + distill integration (US1) -> knowledge entries appear after manual distill
2. Autonomous refresh (US2) -> entries stay current automatically
3. Unified types (US3) -> insights appear alongside concepts
4. Filtering verification (US4) -> confirm no over-inclusion
5. Documentation (Polish) -> README and CLAUDE.md updated

---

## Notes

- All implementation is in a single file: `memory/scripts/sync-memory-to-obsidian.sh`
- The distill skill update (T006) is a markdown edit, not code
- MEMORY.md modifications must use shell commands (sed/awk) per constitution principle III
- The `extract_project_name()` function already exists in the sync script
- Knowledge file paths must be absolute (use `$OUTPUT_DIR/concepts/` and `$OUTPUT_DIR/insights/`)
