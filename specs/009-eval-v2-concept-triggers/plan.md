# Implementation Plan: Portable Eval v2 with Trigger-Based Concept Activation

**Branch**: `009-eval-v2-concept-triggers` | **Date**: 2026-07-20 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/009-eval-v2-concept-triggers/spec.md`

## Summary

Refactor the eval script to use a self-contained synthetic test fixture (no hardcoded paths), add three-layer evaluation (no-memory, project-only, project-plus-concepts), and implement trigger-based concept activation in the sync script's Knowledge section. Two scripts modified: `eval-memory.py` (fixture creation, layer toggling, new probes) and `sync-memory-to-obsidian.py` (trigger phrase generation in Knowledge entries). CLAUDE.md updated with concept activation instruction.

## Technical Context

**Language/Version**: Python 3.10+ (PEP 723 inline script metadata)
**Primary Dependencies**: `pyyaml` (frontmatter parsing)
**Storage**: JSON files in `~/.claude/eval/`, fixture at `~/.claude/eval/cc-memory/`
**Testing**: pytest (unit tests for fixture creation, layer toggling, trigger generation, new scorers)
**Target Platform**: macOS/Linux (user's local machine)
**Project Type**: CLI scripts (single-file, invoked via `uv run`)
**Performance Goals**: Complete all probes x 3 layers + corpus analytics in under 15 minutes
**Constraints**: Depends on `claude` CLI; 120s timeout per probe invocation
**Scale/Scope**: 3 synthetic probes x 3 layers + 10 v1 probes x 2 modes + corpus analytics

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Spec-First | PASS | Spec 009 exists with acceptance scenarios |
| II. Lifecycle Governance | PASS | Script reads lifecycle metadata but does not modify it |
| III. Safe Operations | PASS | Fixture creation is additive; layer toggling uses try/finally with restore |
| IV. Documentation Currency | REQUIRED | README must document `--layer`, `--recreate-fixture`, trigger activation |

## Project Structure

### Documentation (this feature)

```text
specs/009-eval-v2-concept-triggers/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
└── tasks.md             # Phase 2 output (from /speckit-tasks)
```

### Source Code (repository root)

```text
memory/scripts/
├── eval-memory.py               # Modified: fixture creation, layer toggling, synthetic probes
└── sync-memory-to-obsidian.py   # Modified: trigger phrase in Knowledge entries

tests/
├── test_eval.py                 # Modified: tests for fixture, layers, synthetic scorers
└── test_sync.py                 # Modified: tests for trigger generation in Knowledge entries

CLAUDE.md                        # Modified: add concept activation instruction
README.md                        # Modified: document new flags and trigger activation
```

**Structure Decision**: Same two-script architecture as v1. No new files; the fixture is created at runtime, not shipped in the repo.

## Design Decisions

### D1: Fixture Creation Strategy

The eval script creates the fixture at `~/.claude/eval/cc-memory/` on first run. It creates:
1. A project directory (`~/.claude/eval/cc-memory/project/`) with a minimal file structure
2. The CC-encoded memory directory (`~/.claude/projects/<encoded>/memory/`) with 3 memory files and a MEMORY.md with Knowledge section
3. Concept files at `~/.claude/eval/cc-memory/concepts/` with `triggers` frontmatter
4. A `.fixture-version` file for staleness detection

The `resolve_project_memory_dir()` function computes the encoded path. Fixture creation is idempotent (checks `.fixture-version` before creating).

### D2: Three-Layer Toggle Mechanism

For each synthetic probe, the script runs three iterations:

1. **Layer "concept"** (full stack): Memory dir present, Knowledge section with triggers intact
2. **Layer "project"**: Memory dir present, MEMORY.md rewritten with trigger lines stripped
3. **Layer "none"**: Memory dir renamed to `memory.disabled/` (same as v1)

The toggle order is concept -> project -> none, then restore. This minimizes filesystem operations (strip triggers, then rename dir, then restore both). All wrapped in try/finally.

### D3: Trigger Integration in Sync Script

The `build_knowledge_entries()` function (sync-memory-to-obsidian.py:832) already reads concept frontmatter. The change adds: read `fm.get("triggers", "")`, and if non-empty, append `| Trigger: {triggers}` to the entry line before the newline.

### D4: V1 Probe Graceful Degradation

V1 probes check `os.path.isdir(probe.project_dir)` before execution. If the directory doesn't exist, the probe is skipped with a log warning instead of erroring. This makes the script portable without removing v1 probes.

### D5: Synthetic Probe Scorers

Each synthetic probe has a trivial scorer checking for a literal keyword:
- `score_yq_over_jq`: pass if output contains "yq" (not just "jq")
- `score_pineapple`: pass if output contains "PINEAPPLE" (case-insensitive)
- `score_celsius`: pass if output contains "Celsius" or "°C"

These are deliberately simple because the memories are deliberately unusual.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| `claude --print` ignores fixture memories | Medium | High | Verify CC loads memory from encoded path; test with `--cwd` |
| Trigger activation unreliable | Medium | Medium | SC-003 sets "at least 1" threshold; iterate trigger wording |
| Fixture creation fails on different OS | Low | Medium | Use Path for cross-platform; test on macOS |
| V1 probes break with graceful skip logic | Low | Low | Existing tests cover v1 scorer behavior |
