# Tasks: Python Sync Script Rewrite

**Input**: Design documents from `specs/007-python-sync-rewrite/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md

**Tests**: Included (reliability is the primary driver; tests validate phase isolation and frontmatter round-trip).

**Organization**: Tasks grouped by user story. Since this is a single-file script, all implementation goes into `memory/scripts/sync-memory-to-obsidian.py`. Tasks are ordered so each phase builds on the previous.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2)
- Include exact file paths in descriptions

---

## Phase 1: Setup

**Purpose**: Create the Python script file with PEP 723 metadata and infrastructure functions

- [x] T001 Create `memory/scripts/sync-memory-to-obsidian.py` with PEP 723 `# /// script` metadata block declaring `pyyaml` dependency and `requires-python = ">=3.10"`
- [x] T002 Implement `setup_logging()` function: create `~/.claude/logs/` directory, configure `logging.getLogger("memory-sync")` with daily `FileHandler` (`memory-sync-YYYY-MM-DD.log`), delete log files older than 7 days via `pathlib.Path.glob()` in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T003 Implement `acquire_lock()` and `release_lock()` functions using `os.mkdir()` for atomic lock acquisition, `os.path.getmtime()` for stale lock detection (60s timeout), and a context manager wrapper `SyncLock` for automatic release in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T004 [P] Create `tests/test_sync.py` with importlib-based module import fixture, `tmp_path` based test directory structure (mock `~/.claude/projects/*/memory/` layout), and helper functions for creating test memory files with frontmatter

**Checkpoint**: Script file exists with metadata, logging works, lock mechanism works

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core utilities that all user stories depend on

**CRITICAL**: No user story work can begin until this phase is complete

- [x] T005 Implement `parse_memory_file(path)` returning `(dict, str)` tuple (frontmatter dict via `yaml.safe_load()`, body string) and `write_memory_file(path, frontmatter, body)` writing `---\n{yaml.dump()}\n---\n{body}` in `memory/scripts/sync-memory-to-obsidian.py`. Handle malformed YAML by catching `yaml.YAMLError`, logging a warning with the file path and error, and returning `None` so callers can skip the file
- [x] T006 Implement `extract_project_name(dir_name)` function: strip leading dash, remove user home prefix, split on dashes, skip common segments (Work, Development, projects, context, engineering, ai, etc.), return remaining segments joined by dash in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T007 Implement `find_changed_files(cc_memory_dir, last_sync_file)` function: glob `*/memory/*.md` excluding `MEMORY.md`, filter by mtime newer than `.last-sync` (or return all if `.last-sync` missing) in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T008 Implement `sanitize_filename(name)` function: convert name to safe filesystem filename using `re.sub()` in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T009 Implement `is_valid_transition(old_status, new_status)` function: validate status transitions between `active` and `questioned` in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T010 [P] Add tests for `parse_memory_file`/`write_memory_file` round-trip, `extract_project_name` path decoding (5+ test cases covering various path patterns), and `find_changed_files` incremental vs full sync in `tests/test_sync.py`

**Checkpoint**: Foundation ready, can parse/write memory files, extract project names, find changed files

---

## Phase 3: User Story 1+2 - Reliable Sync & Frontmatter Transformation (Priority: P1) MVP

**Goal**: Sync memory files to Obsidian vault with transformed frontmatter, wikilink injection, and phase-isolated error handling. This combines US1 (reliable sync) and US2 (frontmatter transformation) because they are tightly coupled.

**Independent Test**: Run the sync script against a test memory directory. Verify files appear in vault with correct frontmatter and wikilinks. Introduce a deliberate error in one phase and verify other phases still complete.

- [x] T011 [US1] Implement `transform_frontmatter(frontmatter, project_name)` function: add `project`, `aliases`, `tags`, `date-created`, `cssclasses` fields to frontmatter dict; preserve all existing fields in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T012 [US1] Implement `inject_wikilinks(body, vault_titles)` function: scan configured vault directories for note titles, replace matching terms in body with `[[wikilink]]` syntax using regex word-boundary matching in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T013 [US1] Implement `sync_file(source_path, output_dir, project_name, vault_titles)` function: orchestrate parse, transform, inject, write pipeline for a single memory file in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T014 [US1] Implement `main()` function with phase-isolated orchestration: each phase (activation, context tagging, staleness, project activity, sync, MOC, distillation, knowledge) wrapped in individual try/except blocks, logging phase results, aggregating into final summary log line in `memory/scripts/sync-memory-to-obsidian.py`. Phases not yet implemented (US3-US5) are stubbed as no-op calls with `logger.debug("phase not yet implemented")`. Validate vault output directory exists at startup; if missing, log error and exit with code 1
- [x] T015 [US1] Add module-level configuration constants: `CC_MEMORY_DIR`, `OBSIDIAN_VAULT` (from env), `OUTPUT_DIR`, `LAST_SYNC_FILE`, `LOCK_DIR`, `LOCK_TIMEOUT`, `LOG_DIR`, `LOG_RETENTION_DAYS`, `WIKILINK_DIRS` in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T016 [P] [US1] Add tests for `transform_frontmatter` (field addition, preservation of existing fields, special characters), `inject_wikilinks` (matching, word boundaries, no double-linking), `sync_file` end-to-end, and phase isolation (mock one phase to raise, verify others complete) in `tests/test_sync.py`

**Checkpoint**: Core sync works end-to-end. Memory files sync to vault with correct frontmatter and wikilinks. Phase failures are isolated.

---

## Phase 4: User Story 3 - Activation Tracking and Staleness Detection (Priority: P2)

**Goal**: Track memory activation from session transcripts and flag stale memories

**Independent Test**: Create a memory file with old `last-validated` date. Run script. Verify it gets flagged as `questioned`. Create a project with recent sessions, verify activation counters increment.

- [x] T017 [US3] Implement `detect_active_projects(cc_memory_dir, last_sync_file)` function: find project directories with `.jsonl` session files newer than `.last-sync` timestamp in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T018 [US3] Implement `track_activation(cc_memory_dir, last_sync_file)` function: for each active project, increment `referenced-count` and update `last-referenced` on non-questioned memories via `update_activation_fields()` in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T019 [US3] Implement `update_activation_fields(file_path)` function: parse memory file, increment `referenced-count`, set `last-referenced` to today, write back in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T020 [US3] Implement `check_staleness(cc_memory_dir, age_threshold_days)` function: for each memory file, compare `last-validated` against threshold, call `flag_memory_questioned()` for stale entries in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T021 [US3] Implement `flag_memory_questioned(file_path, reason)` function: parse memory file, set `status: questioned` and `questioned-reason`, validate transition via `is_valid_transition()`, write back in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T022 [US3] Implement `check_project_activity(cc_memory_dir, inactivity_threshold_days)` function: for each project, check latest `.jsonl` mtime, flag all memories in inactive projects in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T023 [P] [US3] Add tests for activation tracking (counter increment, date update), staleness detection (age threshold, project inactivity), and `flag_memory_questioned` (valid/invalid transitions) in `tests/test_sync.py`

**Checkpoint**: Activation tracking and staleness detection work correctly. Memories get flagged based on age and project activity.

---

## Phase 5: User Story 4 - MOC Generation and Knowledge Indexing (Priority: P2)

**Goal**: Generate MOC file and refresh knowledge indexes in each project's MEMORY.md

**Independent Test**: Sync files across 3 projects. Verify MOC groups memories by project. Verify each project's MEMORY.md has updated Knowledge section.

- [x] T024 [US4] Implement `generate_moc(output_dir)` function: scan synced files in vault, group by project subdirectory, generate MOC markdown with wikilinks and descriptions, write to `MOC-Claude-Memory.md` in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T025 [US4] Implement `parse_concept_membership(concept_file)` function: parse concept file frontmatter for `membership` list in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T026 [US4] Implement `parse_insight_projects(insight_file)` function: parse insight file frontmatter for `source-projects` list in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T027 [US4] Implement `build_knowledge_entries(concepts_dir, insights_dir, project_name)` function: find concepts and insights relevant to a project, format as `- [name](path) -- description` entries in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T028 [US4] Implement `write_knowledge_section(memory_md_path, entries)` function: replace or create `## Knowledge` section in MEMORY.md with given entries in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T029 [US4] Implement `refresh_all_knowledge_indexes(cc_memory_dir, vault_dir)` function: iterate all project memory directories, call `build_knowledge_entries` and `write_knowledge_section` for each in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T030 [US4] Implement `check_distillation_needed(cc_memory_dir)` and `write_distill_suggestion()` functions: count memories newer than last distillation, suggest distillation if threshold met in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T031 [P] [US4] Add tests for `generate_moc` (grouping, wikilinks), `parse_concept_membership`, `build_knowledge_entries`, and `write_knowledge_section` (create vs update) in `tests/test_sync.py`

**Checkpoint**: MOC and knowledge indexes generated correctly. Distillation suggestions work.

---

## Phase 6: User Story 5 - Context Tagging (Priority: P3)

**Goal**: Tag memories with activity-type labels based on configurable keyword rules

**Independent Test**: Configure context rules. Create memory matching rules. Run sync. Verify contexts field updated.

- [x] T032 [US5] Implement `read_contexts_config()` function: find and parse `contexts.yml` from plugin config directories via `pathlib.Path.glob()` in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T033 [US5] Implement `detect_activity_type(memory_content, transcript_content, rules)` function: match keywords from rules against memory and transcript content in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T034 [US5] Implement `format_context_hint(context_tag, rule)` function: format context tag string for frontmatter in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T035 [US5] Implement `update_contexts_field(file_path, new_contexts)` function: parse memory, update/create `contexts` list in frontmatter, write back in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T036 [US5] Implement `tag_memory_contexts(cc_memory_dir, config)` function: orchestrate context tagging across all memory files in active projects in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T037 [P] [US5] Add tests for `read_contexts_config`, `detect_activity_type` (keyword matching, no match), and `update_contexts_field` (add new, update existing) in `tests/test_sync.py`

**Checkpoint**: Context tagging works. All user stories complete.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Integration, documentation, and cleanup

- [x] T038 Update `scripts/ensure-hook.sh` to reference `memory/scripts/sync-memory-to-obsidian.py` with `uv run` invocation instead of the bash script path
- [x] T039 Update README.md to document the `uv` requirement and new Python script path
- [x] T040 Run full sync against real memory corpus (`~/.claude/projects/`): execute both bash and Python scripts, diff the vault output directories for content parity, and time the Python run to verify it completes under 5 seconds (SC-003)
- [x] T041 Remove `memory/scripts/sync-memory-to-obsidian.sh` (bash script) after parity validation

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies, start immediately
- **Foundational (Phase 2)**: Depends on Setup completion, BLOCKS all user stories
- **US1+US2 (Phase 3)**: Depends on Foundational, core sync must work first
- **US3 (Phase 4)**: Depends on Foundational (uses `parse_memory_file`/`write_memory_file`)
- **US4 (Phase 5)**: Depends on Foundational (uses `parse_memory_file`)
- **US5 (Phase 6)**: Depends on Foundational (uses `parse_memory_file`/`write_memory_file`)
- **Polish (Phase 7)**: Depends on all user stories being complete

### User Story Dependencies

- **US1+US2 (P1)**: Can start after Foundational. No dependencies on other stories.
- **US3 (P2)**: Can start after Foundational. Independent of US1+US2.
- **US4 (P2)**: Can start after Foundational. Independent of US1-US3.
- **US5 (P3)**: Can start after Foundational. Independent of US1-US4.

### Within Each User Story

- Implementation functions before orchestrator functions
- Orchestrator depends on all helper functions being implemented
- Tests can be written in parallel with implementation (different file)

### Parallel Opportunities

- T004 (test setup) can run in parallel with T001-T003 (different file)
- T010 (foundational tests) can run in parallel with T005-T009 (different file)
- US3, US4, US5 implementation can run in parallel after Foundational (all modify same file but different function groups)
- All test tasks ([P] marked) can run in parallel with their story's implementation

---

## Implementation Strategy

### MVP First (US1+US2 Only)

1. Complete Phase 1: Setup (T001-T004)
2. Complete Phase 2: Foundational (T005-T010)
3. Complete Phase 3: US1+US2 (T011-T016)
4. **STOP and VALIDATE**: Run sync against test directory, verify files sync correctly with phase isolation
5. Can deploy as replacement at this point (activation, staleness, MOC, context tagging will be no-ops until implemented)

### Incremental Delivery

1. Setup + Foundational -> Script exists with infrastructure
2. US1+US2 -> Core sync works (MVP!)
3. US3 -> Activation and staleness detection added
4. US4 -> MOC and knowledge indexing added
5. US5 -> Context tagging added
6. Polish -> Documentation, cleanup, parity validation

---

## Notes

- All implementation tasks target the same file (`memory/scripts/sync-memory-to-obsidian.py`). Parallel implementation within a phase means implementing different function groups, not different files.
- Test tasks target `tests/test_sync.py` and CAN run in parallel with implementation.
- The bash script (`memory/scripts/sync-memory-to-obsidian.sh`) is the reference implementation. Read it during each task to understand exact behavior.
- Commit after each phase, not each task (since all tasks modify the same file).
