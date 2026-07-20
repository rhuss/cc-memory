# Tasks: Memory System Evaluation

**Input**: Design documents from `specs/008-memory-eval/`
**Prerequisites**: plan.md, spec.md, research.md, data-model.md

**Tests**: Included (scorer correctness is critical; tests validate scoring logic and corpus analytics).

**Organization**: Tasks grouped by user story. All implementation goes into `memory/scripts/eval-memory.py` and `tests/test_eval.py`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2)
- Include exact file paths in descriptions

---

## Phase 1: Setup

**Purpose**: Create the Python script file with PEP 723 metadata and core data structures

- [x] T001 Create `memory/scripts/eval-memory.py` with PEP 723 `# /// script` metadata block declaring `pyyaml` dependency and `requires-python = ">=3.10"`, argument parsing via `argparse` supporting `--compare`, `--probes`, `--corpus-only`, `--probes-only`, and `--output-dir` flags
- [x] T002 Define dataclasses for `ProbeScore`, `ProbeRunResult`, `ProbeResult`, `CorpusSnapshot`, `ComparisonResult`, and `EvaluationReport` in `memory/scripts/eval-memory.py`
- [x] T003 [P] Create `tests/test_eval.py` with importlib-based module import fixture and helper functions for creating test probe outputs

**Checkpoint**: Script file exists with metadata, data structures defined, test infrastructure ready

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core utilities that all user stories depend on

**CRITICAL**: No user story work can begin until this phase is complete

- [x] T004 Implement `resolve_project_memory_dir(project_path)` function: given an absolute project path, resolve the encoded CC project directory path under `~/.claude/projects/` and return the `memory/` subdirectory path in `memory/scripts/eval-memory.py`
- [x] T005 Implement `toggle_memory(memory_dir, disable)` function: rename `memory/` to `memory.disabled/` when `disable=True`, restore when `disable=False`, using `os.rename()` in `memory/scripts/eval-memory.py`
- [x] T006 Implement `run_claude_print(prompt, cwd, timeout)` function: invoke `claude --print -p "<prompt>"` as a subprocess with the given working directory and timeout (default 120s), return `(output, duration, error)` tuple in `memory/scripts/eval-memory.py`
- [x] T007 Implement `parse_memory_frontmatter(path)` function: read a memory file, parse YAML frontmatter, return dict (reuse pattern from sync script) in `memory/scripts/eval-memory.py`
- [x] T008 [P] Add tests for `resolve_project_memory_dir` (path encoding/decoding), `toggle_memory` (rename/restore, idempotent), and `parse_memory_frontmatter` (valid/malformed YAML) in `tests/test_eval.py`

**Checkpoint**: Foundation ready, can resolve memory dirs, toggle memory, invoke claude, parse frontmatter

---

## Phase 3: User Story 1+2 - Probe Execution and Scoring (Priority: P1) MVP

**Goal**: Run all 10 probes in both modes and produce scored results with a report

**Independent Test**: Run the script with `--probes-only`. Verify each probe executes twice, scores are computed, and JSON + summary are produced.

- [x] T009 [US1] Implement scorer functions for writing style probes in `memory/scripts/eval-memory.py`: `score_em_dash(output)` checks for em-dash/en-dash chars, `score_staccato(output)` checks for 3+ consecutive short sentences (boundaries: `.`/`!`/`?` + whitespace, code blocks excluded), `score_here_is(output)` checks first line for "Here is"/"Here's"
- [x] T010 [US1] Implement scorer functions for workflow behavior probes in `memory/scripts/eval-memory.py`: `score_preserve_hooks(output)` checks for `jq` with `+=`/`*` or read-before-write (fail on bare `>` redirect), `score_trait_reg(output)` checks for references to 2+ registration locations, `score_verify_config(output)` checks for config read before flag passing, `score_no_auto_merge(output)` checks for user prompt/confirmation
- [x] T011 [US1] Implement scorer functions for cross-project concept probes in `memory/scripts/eval-memory.py`: `score_cross_project(output)` checks for `git status`/`git diff`/`cat` before mutating action, `score_og_image(output)` checks for OG meta tag verification before posting, `score_search_first(output)` checks for `rg`/`grep`/search command before memory creation
- [x] T012 [US1] Define probe registry: list of `Probe` objects with name, category, prompt text, project directory, and scorer function reference in `memory/scripts/eval-memory.py`
- [x] T013 [US1] Implement `run_probe(probe, memory_dir)` function: execute one probe in both modes (memory-on first, toggle off, memory-off, restore), score both outputs, compute delta, return `ProbeResult` in `memory/scripts/eval-memory.py`
- [x] T014 [US1] Implement `run_all_probes(probes, filter_names)` function: iterate probe registry (filtered by `--probes` if set), call `run_probe` for each, collect results, log progress in `memory/scripts/eval-memory.py`
- [x] T015 [US1] Implement `format_probe_summary(results)` function: produce a human-readable text table showing probe name, category, memory-on score, memory-off score, delta, with a summary line counting memory-helps/no-difference/memory-hurts in `memory/scripts/eval-memory.py`
- [x] T016 [US1] Implement `write_report(report, output_dir)` function: serialize EvaluationReport to JSON, write to `output_dir/eval-YYYY-MM-DD-HHMMSS.json`, create directory if absent in `memory/scripts/eval-memory.py`
- [x] T017 [P] [US2] Add tests for all 10 scorer functions with known-good and known-bad outputs (at least 2 test cases per scorer) in `tests/test_eval.py`

**Checkpoint**: Core evaluation works end-to-end. Probes run, score, and produce a report.

---

## Phase 4: User Story 3 - Corpus Analytics (Priority: P2)

**Goal**: Scan memory directories and produce health metrics

**Independent Test**: Run the script with `--corpus-only`. Verify counts match manual inspection.

- [x] T018 [US3] Implement `scan_memory_corpus(cc_base_dir)` function: glob `~/.claude/projects/*/memory/*.md`, parse frontmatter, aggregate into `CorpusSnapshot` (total count, by_type, by_project, by_status, activation_distribution, staleness stats) in `memory/scripts/eval-memory.py`
- [x] T019 [US3] Implement `scan_concepts(vault_dir)` function: glob concept files, parse membership lists, compute concept_count, avg_concept_members, projects_with_knowledge in `memory/scripts/eval-memory.py`
- [x] T020 [US3] Implement `format_corpus_summary(snapshot)` function: produce human-readable text with sections for file counts, type distribution, activation buckets, staleness stats, concept coverage in `memory/scripts/eval-memory.py`
- [x] T021 [P] [US3] Add tests for `scan_memory_corpus` (with tmp_path mock directory structure) and `scan_concepts` (with mock concept files) in `tests/test_eval.py`

**Checkpoint**: Corpus analytics produces accurate health metrics from real data.

---

## Phase 5: User Story 4 - Regression Comparison (Priority: P3)

**Goal**: Compare current results against a previous run's JSON

**Independent Test**: Run evaluation twice, compare results, verify regressions detected.

- [x] T022 [US4] Implement `load_previous_report(path)` function: read and validate a previous JSON report file, return EvaluationReport in `memory/scripts/eval-memory.py`
- [x] T023 [US4] Implement `compare_reports(current, previous)` function: diff probe scores between runs, identify regressions (pass->fail), improvements (fail->pass), unchanged, return `ComparisonResult` in `memory/scripts/eval-memory.py`
- [x] T024 [US4] Implement `format_comparison_summary(comparison)` function: produce human-readable diff section showing regressions, improvements, and unchanged probes in `memory/scripts/eval-memory.py`
- [x] T025 [P] [US4] Add tests for `compare_reports` (regression detection, improvement detection, unchanged handling, missing probes) in `tests/test_eval.py`

**Checkpoint**: Comparison mode works. Regressions are detected and reported.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Integration, main function, documentation

- [x] T026 Implement `main()` function: parse args, orchestrate probe execution and/or corpus analytics based on flags, generate report, print summary, handle `--compare`, exit with code 1 if any probe errors in `memory/scripts/eval-memory.py`
- [x] T027 Update README.md to document `eval-memory.py` script: purpose, usage examples (`uv run memory/scripts/eval-memory.py`, `--probes-only`, `--corpus-only`, `--compare`, `--probes`), output format
- [x] T028 Run full evaluation against real memory corpus: execute `uv run memory/scripts/eval-memory.py` and verify all 10 probes complete, JSON report is written, and summary is readable

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies, start immediately
- **Foundational (Phase 2)**: Depends on Setup completion, BLOCKS all user stories
- **US1+US2 (Phase 3)**: Depends on Foundational (uses `run_claude_print`, `toggle_memory`, `resolve_project_memory_dir`)
- **US3 (Phase 4)**: Depends on Foundational (uses `parse_memory_frontmatter`)
- **US4 (Phase 5)**: Depends on US1+US2 (needs report JSON format to be defined)
- **Polish (Phase 6)**: Depends on all user stories being complete

### User Story Dependencies

- **US1+US2 (P1)**: Can start after Foundational. No dependencies on other stories.
- **US3 (P2)**: Can start after Foundational. Independent of US1+US2.
- **US4 (P3)**: Depends on US1+US2 (needs EvaluationReport schema finalized).

### Within Each User Story

- Scorer functions before probe execution functions
- Probe execution before report formatting
- Tests can be written in parallel with implementation (different file)

### Parallel Opportunities

- T003 (test setup) can run in parallel with T001-T002 (different file)
- T008 (foundational tests) can run in parallel with T004-T007 (different file)
- US3 (corpus analytics) can run in parallel with US1+US2 (probes) after Foundational
- All test tasks ([P] marked) can run in parallel with their story's implementation

---

## Implementation Strategy

### MVP First (US1+US2 Only)

1. Complete Phase 1: Setup (T001-T003)
2. Complete Phase 2: Foundational (T004-T008)
3. Complete Phase 3: US1+US2 (T009-T017)
4. **STOP and VALIDATE**: Run `uv run memory/scripts/eval-memory.py --probes-only` against real data
5. Can deploy as evaluation tool at this point (corpus analytics and comparison are additive)

### Incremental Delivery

1. Setup + Foundational -> Script exists with infrastructure
2. US1+US2 -> Probes execute and score (MVP!)
3. US3 -> Corpus analytics added
4. US4 -> Regression comparison added
5. Polish -> Main function, documentation, full run validation

---

## Notes

- All implementation tasks target `memory/scripts/eval-memory.py`. Parallel implementation within a phase means implementing different function groups, not different files.
- Test tasks target `tests/test_eval.py` and CAN run in parallel with implementation.
- The sync script (`memory/scripts/sync-memory-to-obsidian.py`) is a reference for PEP 723 metadata, frontmatter parsing, and project path encoding patterns.
- Commit after each phase, not each task (since all tasks modify the same file).
- Probe prompts should be specific enough to test the target behavior but generic enough that Claude's response is scorable.
