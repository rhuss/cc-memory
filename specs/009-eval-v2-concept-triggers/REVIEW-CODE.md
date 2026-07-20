# Code Review: Portable Eval v2 with Trigger-Based Concept Activation

**Spec:** specs/009-eval-v2-concept-triggers/spec.md
**Date:** 2026-07-20
**Reviewer:** Claude (speckit.spex-gates.review-code)

## Compliance Summary

**Overall Score: 100% (24/24)**

- Functional Requirements: 24/24 (100%)
- Error Handling: Edge cases covered (incomplete fixture, missing CLI, missing concept files)
- Backward Compatibility: All existing flags preserved

## Detailed Review

### Synthetic Test Fixture (FR-001 to FR-005)

#### FR-001: Self-contained synthetic test project at `~/.claude/eval/cc-memory/`
**Implementation:** `memory/scripts/eval-memory.py` lines 289, 440-472
**Status:** Compliant
**Notes:** `FIXTURE_DIR = Path.home() / ".claude" / "eval" / "cc-memory"`. `create_fixture()` creates the full directory structure. `ensure_fixture()` checks existence before creating.

#### FR-002: Memory directory with 3 deliberately unusual rules
**Implementation:** `memory/scripts/eval-memory.py` lines 297-352
**Status:** Compliant
**Notes:** `create_fixture_memories()` creates yq-over-jq, pineapple-errors, and celsius-only memory files with frontmatter.

#### FR-003: Concept files with triggers frontmatter and MEMORY.md Knowledge section
**Implementation:** `memory/scripts/eval-memory.py` lines 355-437
**Status:** Compliant
**Notes:** `create_fixture_concepts()` creates 2 concept files with `triggers` frontmatter. `create_fixture_knowledge_section()` writes MEMORY.md with `| Trigger:` entries.

#### FR-004: `.fixture-version` marker file
**Implementation:** `memory/scripts/eval-memory.py` line 461
**Status:** Compliant
**Notes:** `version_file = fixture_dir / ".fixture-version"` written with `FIXTURE_VERSION` constant.

#### FR-005: `--recreate-fixture` flag
**Implementation:** `memory/scripts/eval-memory.py` lines 207, 475-506
**Status:** Compliant
**Notes:** Flag in `parse_args()`, handled by `ensure_fixture(recreate=args.recreate_fixture)`.

### Three-Layer Evaluation (FR-006 to FR-012)

#### FR-006: Three evaluation layers (no-memory, project-only, project-plus-concepts)
**Implementation:** `memory/scripts/eval-memory.py` lines 128-133, 1199-1269
**Status:** Compliant
**Notes:** `EvaluationLayer` enum with NONE, PROJECT, CONCEPT. `run_layered_probe()` handles all three.

#### FR-007: No-memory layer renames memory directory away
**Implementation:** `memory/scripts/eval-memory.py` line 1239
**Status:** Compliant
**Notes:** `toggle_memory(memory_dir, disable=True)` for `EvaluationLayer.NONE`.

#### FR-008: Project-only layer strips Knowledge trigger entries from MEMORY.md
**Implementation:** `memory/scripts/eval-memory.py` lines 1151-1178, 1227-1228
**Status:** Compliant
**Notes:** `toggle_knowledge(memory_dir, strip=True)` strips lines containing `| Trigger:`.

#### FR-009: Project-plus-concepts layer has full memory and Knowledge with triggers
**Implementation:** `memory/scripts/eval-memory.py` lines 1216-1217
**Status:** Compliant
**Notes:** Runs without modifications; memory dir present, Knowledge section intact.

#### FR-010: JSON report includes per-layer scores and delta summary
**Implementation:** `memory/scripts/eval-memory.py` lines 1493-1542
**Status:** Compliant
**Notes:** `_serialize_report()` includes `layered_probes` section with per-layer scores and `layer_deltas`. Report version "2.0".

#### FR-011: `--layer` flag accepting none/project/concept/all (default: all)
**Implementation:** `memory/scripts/eval-memory.py` lines 205-209
**Status:** Compliant
**Notes:** `parser.add_argument("--layer", choices=["none", "project", "concept", "all"], default="all")`.

#### FR-012: `--layer all` runs each synthetic probe once per layer
**Implementation:** `memory/scripts/eval-memory.py` lines 2117-2119
**Status:** Compliant
**Notes:** Sets `layers = [EvaluationLayer.NONE, EvaluationLayer.PROJECT, EvaluationLayer.CONCEPT]` when `args.layer == "all"`.

### Portability (FR-013 to FR-015)

#### FR-013: No hardcoded user-specific project paths
**Implementation:** `memory/scripts/eval-memory.py` lines 966-970
**Status:** Compliant
**Notes:** All paths use `Path.home()` (environment-derived) or environment variables. `CC_MEMORY_PROJECT` uses `os.environ.get("EVAL_CC_MEMORY_DIR", ...)` with `Path.home()`. `CC_SUPERPOWERS_PROJECT` defaults to empty string. V1 probes skip gracefully when paths don't exist.

#### FR-014: Works for any user with zero manual setup
**Implementation:** `memory/scripts/eval-memory.py` lines 440-506
**Status:** Compliant
**Notes:** Synthetic probes use auto-created fixture. V1 probes skip gracefully. Script checks for `claude` CLI existence.

#### FR-015: Creates both project directory and CC-encoded memory directory
**Implementation:** `memory/scripts/eval-memory.py` lines 454-459
**Status:** Compliant
**Notes:** `_encode_project_path()` computes CC-encoded path. Both `project_dir` and `memory_dir` (at CC-encoded location) are created.

### Trigger-Based Concept Activation (FR-016 to FR-019)

#### FR-016: Sync script reads triggers from concept frontmatter
**Implementation:** `memory/scripts/sync-memory-to-obsidian.py` lines 851-852
**Status:** Compliant
**Notes:** `triggers = fm.get("triggers", "")`, `trigger_suffix = f" | Trigger: {triggers}" if triggers else ""`.

#### FR-017: Knowledge entry format with triggers
**Implementation:** `memory/scripts/sync-memory-to-obsidian.py` line 853
**Status:** Compliant
**Notes:** Entry format: `- [{c_name}]({cfile}) -- {c_desc}{ctx_hint}{trigger_suffix}`. Matches spec format.

#### FR-018: Concept files without triggers produce standard Knowledge entries
**Implementation:** `memory/scripts/sync-memory-to-obsidian.py` line 852
**Status:** Compliant
**Notes:** When triggers empty, `trigger_suffix = ""`, producing standard format. Verified by `test_concept_without_triggers`.

#### FR-019: CLAUDE.md includes trigger activation instruction
**Implementation:** `CLAUDE.md` lines 33-34
**Status:** Compliant
**Notes:** Instruction reads: "When your current task matches any of the listed trigger keywords, read the linked concept file before proceeding."

### Backward Compatibility (FR-020 to FR-022)

#### FR-020: Existing flags continue to work
**Implementation:** `memory/scripts/eval-memory.py` `parse_args()`
**Status:** Compliant
**Notes:** `--probes`, `--corpus-only`, `--probes-only`, `--compare`, `--output-dir` all present. Verified by `TestBackwardCompatibility`.

#### FR-021: Corpus analytics preserved unchanged
**Implementation:** `memory/scripts/eval-memory.py`
**Status:** Compliant
**Notes:** `scan_memory_corpus()` and `scan_concepts()` functions intact. Corpus analytics run when not `--probes-only`.

#### FR-022: V1 probes remain and skip when directory missing
**Implementation:** `memory/scripts/eval-memory.py` lines 1370-1376
**Status:** Compliant
**Notes:** Checks `if not probe.project_dir or not Path(probe.project_dir).is_dir()`, logs warning, skips. V1 probes remain in `PROBE_REGISTRY`.

### Documentation (FR-023 to FR-024)

#### FR-023: README documents new flags
**Implementation:** `README.md` lines 459-491
**Status:** Compliant
**Notes:** Documents `--layer`, `--recreate-fixture` with usage examples. Three-layer evaluation table at lines 484-491.

#### FR-024: README documents trigger-based concept activation
**Implementation:** `README.md` lines 493-495
**Status:** Compliant
**Notes:** Dedicated section explaining trigger format and activation mechanism.

## Extra Features (Not in Spec)

#### Context hint in Knowledge entries
**Location:** `memory/scripts/sync-memory-to-obsidian.py` line 853
**Description:** `{ctx_hint}` adds `(when: ...)` context before trigger suffix
**Assessment:** Pre-existing feature, not added by this spec. Compatible with trigger format.

## Code Quality Notes

- Try/finally blocks in `run_layered_probe()` ensure fixture state is always restored
- `SyntheticFixture` dataclass provides clean interface for fixture components
- Version-based fixture staleness detection prevents stale test data
- Scorer functions are deliberately simple (keyword matching), appropriate for unusual-rule probes

## Recommendations

### Critical (Must Fix)
None.

### Spec Evolution Candidates
None.

### Optional Improvements
None identified.

## Conclusion

Implementation is 100% compliant with all 24 functional requirements. All edge cases from the spec are handled (incomplete fixture detection, missing CLI, missing concept files, no Knowledge section). Backward compatibility is maintained. Documentation is complete.

---

## Deep Review Report

**Date:** 2026-07-20
**Review Mode:** Sequential (5 perspectives, single-agent)
**External Tools:** All disabled (coderabbit=false, copilot=false, codex=false)
**Test Command:** `pytest tests/` (timeout: 300s)

### Perspectives Executed

| # | Perspective | Focus | Findings |
|---|------------|-------|----------|
| 1 | Correctness | Logical errors, spec violations, data flow | 1 Minor |
| 2 | Architecture & Idioms | Design patterns, separation of concerns | 0 |
| 3 | Security | Path traversal, injection, sensitive data | 0 |
| 4 | Production Readiness | Error handling, logging, performance | 0 |
| 5 | Test Quality | Coverage gaps, mock strategy, edge cases | 0 |

### Findings Summary

| ID | Severity | File | Line | Description |
|----|----------|------|------|-------------|
| FINDING-1 | Minor | `memory/scripts/eval-memory.py` | 2119 | Redundant `elif args.layer != "all"` could be simplified to `else` |

### Gate Result

**PASS** -- Critical: 0, Important: 0, Minor: 1, Notable: 0

No fix loop required (Critical + Important = 0).

### Test Suite

All tests passing (verified via `pytest tests/`).

### Files Reviewed

1. `CLAUDE.md` -- trigger activation instruction (FR-019)
2. `memory/scripts/eval-memory.py` -- fixture creation, layer toggling, synthetic probes (FR-001 to FR-015, FR-020 to FR-022)
3. `memory/scripts/sync-memory-to-obsidian.py` -- trigger phrase in Knowledge entries (FR-016 to FR-018)
4. `README.md` -- documentation updates (FR-023, FR-024)
5. `tests/test_eval.py` -- comprehensive tests for new features
6. `tests/test_sync.py` -- tests for trigger generation

### Key Observations

- **State restoration is robust**: `run_layered_probe()` uses try/finally to guarantee fixture state is restored after each layer evaluation, even on errors.
- **Fixture creation is idempotent**: Version-based staleness detection prevents unnecessary recreation while supporting schema evolution via `--recreate-fixture`.
- **V1 backward compatibility preserved**: Existing probes, flags, and corpus analytics are untouched. V1 probes gracefully skip when their project directories do not exist.
- **Security surface is minimal**: No shell injection vectors, no user-controlled path components, no credential handling. All paths derived from `Path.home()` or environment variables.
- **Test coverage is comprehensive**: All major components tested including fixture creation, layer toggling, synthetic scorers, trigger generation, backward compatibility, and report comparison.
