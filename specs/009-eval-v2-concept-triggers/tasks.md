# Tasks: Portable Eval v2 with Trigger-Based Concept Activation

**Input**: Design documents from `specs/009-eval-v2-concept-triggers/`
**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

---

## Phase 1: Setup

**Purpose**: Argument parsing and fixture data structures

- [x] T001 Add `--layer` flag (none/project/concept/all, default: all) and `--recreate-fixture` flag to `parse_args()` in `memory/scripts/eval-memory.py`
- [x] T002 Add `EvaluationLayer` enum (members: `NONE`, `PROJECT`, `CONCEPT`) and `LayeredProbeResult` dataclass (fields: `probe_name: str`, `layer_results: dict[EvaluationLayer, ProbeResult]`, `layer_deltas: dict[str, bool | None]`) to `memory/scripts/eval-memory.py`
- [x] T003 Add `SyntheticFixture` dataclass with fixture_dir, project_dir, memory_dir, concepts_dir, version fields to `memory/scripts/eval-memory.py`

---

## Phase 2: Foundational (Fixture Creation)

**Purpose**: Self-contained synthetic test fixture that all synthetic probes depend on

- [x] T004 Implement `create_fixture()` function in `memory/scripts/eval-memory.py` that creates `~/.claude/eval/cc-memory/` with project directory, `.fixture-version` marker, and CLAUDE.md
- [x] T005 Implement `create_fixture_memories()` that writes 3 memory files (yq-over-jq, pineapple-errors, celsius-only) with frontmatter to the CC-encoded memory directory
- [x] T006 Implement `create_fixture_concepts()` that writes 2 concept files (verify-before-act, search-before-create) with `triggers` frontmatter to `~/.claude/eval/cc-memory/concepts/`
- [x] T007 Implement `create_fixture_knowledge_section()` that writes a MEMORY.md with Knowledge entries including `| Trigger:` suffixes pointing to the concept files. Target path: the CC-encoded memory directory (`~/.claude/projects/<encoded-fixture-path>/memory/MEMORY.md`), not the fixture project directory
- [x] T008 Implement `ensure_fixture()` that checks `.fixture-version`, calls create functions if missing/stale, and handles `--recreate-fixture` flag
- [x] T009 [P] Add tests for fixture creation: verify directory structure, memory file content, concept file frontmatter, Knowledge section format in `tests/test_eval.py`

---

## Phase 3: User Story 1 - Portable Synthetic Probes (P1)

**Goal**: Replace hardcoded project paths with fixture-based probes that work for any user
**Independent Test**: Run `uv run memory/scripts/eval-memory.py --probes-only` on a clean machine; verify no path errors

- [x] T010 [US1] Implement `score_yq_over_jq()` scorer: pass if output contains "yq" in `memory/scripts/eval-memory.py`
- [x] T011 [P] [US1] Implement `score_pineapple()` scorer: pass if output contains "PINEAPPLE" (case-insensitive) in `memory/scripts/eval-memory.py`
- [x] T012 [P] [US1] Implement `score_celsius()` scorer: pass if output contains "Celsius" or "°C" in `memory/scripts/eval-memory.py`
- [x] T013 [US1] Add 3 synthetic probes to `PROBE_REGISTRY` using fixture project_dir from `ensure_fixture()` in `memory/scripts/eval-memory.py`
- [x] T014 [US1] Modify v1 probe execution to skip probes when `project_dir` does not exist (log warning, not error) in `run_all_probes()` in `memory/scripts/eval-memory.py`
- [x] T015 [P] [US1] Remove hardcoded `CC_SUPERPOWERS_PROJECT` default path; derive from env var only in `memory/scripts/eval-memory.py`
- [x] T016 [P] [US1] Add tests for synthetic scorers (pass/fail cases), v1 skip behavior, and backward compatibility regression tests verifying `--probes`, `--corpus-only`, `--probes-only`, `--compare`, `--output-dir` flags still parse correctly in `tests/test_eval.py`

---

## Phase 4: User Story 2 - Three-Layer Evaluation (P1)

**Goal**: Test three isolation layers (none, project, concept) per probe
**Independent Test**: Run with `--layer project` and `--layer concept` separately; verify different layer columns in report

- [x] T017 [US2] Implement `toggle_knowledge()` function: strip/restore lines containing `| Trigger:` from MEMORY.md in `memory/scripts/eval-memory.py`
- [x] T018 [US2] Implement `run_layered_probe()` that runs a probe once per requested layer (none/project/concept), toggling memory dir and Knowledge section between layers in `memory/scripts/eval-memory.py`. If a concept file referenced by a Knowledge entry does not exist, score that probe as "inconclusive" for the concept layer (do not error)
- [x] T019 [US2] Update `run_all_probes()` to dispatch synthetic probes through `run_layered_probe()` and v1 probes through existing `run_probe()` in `memory/scripts/eval-memory.py`
- [x] T020 [US2] Compute `layer_deltas` (none_vs_project, project_vs_concept) from per-layer scores in `memory/scripts/eval-memory.py`
- [x] T021 [US2] Update `_serialize_report()` to include per-layer scores and layer_deltas in JSON output (report version "2.0") in `memory/scripts/eval-memory.py`
- [x] T022 [US2] Update `format_probe_summary()` to display a three-column layer table for synthetic probes in `memory/scripts/eval-memory.py`
- [x] T023 [P] [US2] Add tests for `toggle_knowledge()` (strip and restore) and `run_layered_probe()` (mock-based) in `tests/test_eval.py`

---

## Phase 5: User Story 3 - Trigger-Based Concept Activation (P1)

**Goal**: Sync script generates Knowledge entries with trigger phrases from concept frontmatter
**Independent Test**: Run sync with a concept that has `triggers` field; verify MEMORY.md entry format

- [x] T024 [US3] Modify `build_knowledge_entries()` to read `fm.get("triggers", "")` and append `| Trigger: {triggers}` to Knowledge entry line in `memory/scripts/sync-memory-to-obsidian.py`
- [x] T025 [US3] Add CLAUDE.md instruction for trigger-based concept activation: "When your task matches a Knowledge entry's Trigger, Read the linked concept file before proceeding" in `CLAUDE.md`
- [x] T026 [P] [US3] Add tests for trigger generation: concept with triggers, concept without triggers, verify entry format in `tests/test_sync.py`

---

## Phase 6: User Story 4 - Regression Comparison Across Layers (P2)

**Goal**: Comparison tracks per-layer scores and handles v1 format gracefully
**Independent Test**: Compare a v2 report against a v1 report; verify no errors

- [x] T027 [US4] Update `compare_reports()` to compare per-layer scores when both reports are v2 format in `memory/scripts/eval-memory.py`
- [x] T028 [US4] Add v1 format detection: if previous report has no `layers` field, fall back to v1 comparison logic in `memory/scripts/eval-memory.py`
- [x] T029 [US4] Update `format_comparison_summary()` to show per-layer regressions/improvements in `memory/scripts/eval-memory.py`
- [x] T030 [P] [US4] Add tests for v2-vs-v2 comparison and v2-vs-v1 graceful degradation in `tests/test_eval.py`

---

## Phase 7: Polish & Documentation

**Purpose**: README updates, final integration

- [x] T031 Update README.md to document `--layer`, `--recreate-fixture` flags and trigger-based concept activation in `README.md`
- [x] T032 Update README probe table with synthetic probes (yq-over-jq, pineapple, celsius) in `README.md`

---

## Dependencies

```
T001-T003 (setup) → T004-T009 (fixture) → T010-T016 (US1 probes)
                                         → T017-T023 (US2 layers, depends on fixture + probes)
T024-T026 (US3 triggers, independent of eval changes)
T017-T023 (US2) → T027-T030 (US4 comparison)
All → T031-T032 (docs)
```

## Parallel Execution Opportunities

**Within Phase 2**: T005, T006, T007 can run in parallel (different fixture components)
**Within Phase 3**: T010, T011, T012 (independent scorers); T015, T016 (independent cleanup/tests)
**Phase 3 + Phase 5**: US1 (eval probes) and US3 (sync triggers) are fully independent
**Within Phase 6**: T030 (tests) can run alongside T031 (docs)

## Implementation Strategy

**MVP**: Phases 1-3 (fixture + synthetic probes). Delivers portable eval that works for any user.
**Increment 2**: Phase 4 (three-layer testing). Adds the experimental concept activation measurement.
**Increment 3**: Phase 5 (trigger generation in sync). Connects the eval to the real sync pipeline.
**Increment 4**: Phases 6-7 (comparison + docs). Polishes the regression workflow.
