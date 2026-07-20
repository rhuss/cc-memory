# Implementation Plan: Memory System Evaluation

**Branch**: `008-memory-eval` | **Date**: 2026-07-16 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/008-memory-eval/spec.md`

## Summary

Build a single-file Python evaluation script (`memory/scripts/eval-memory.py`) that measures whether cc-memory's curated context improves Claude Code behavior. The script runs 10 replay probes (each executed twice via `claude --print`: memory-on vs memory-off) and collects corpus health metrics, producing a JSON report + human-readable summary. Follows the same PEP 723 single-file pattern as the sync script.

## Technical Context

**Language/Version**: Python 3.10+ (PEP 723 inline script metadata)
**Primary Dependencies**: `pyyaml` (frontmatter parsing for corpus analytics)
**Storage**: JSON files in `~/.claude/eval/`
**Testing**: pytest (unit tests for scorers, integration tests for corpus analytics)
**Target Platform**: macOS/Linux (user's local machine)
**Project Type**: CLI script (single-file, invoked via `uv run`)
**Performance Goals**: Complete all 10 probes x 2 modes + corpus analytics in under 10 minutes
**Constraints**: Depends on `claude` CLI being installed and authenticated; 120s timeout per probe invocation
**Scale/Scope**: 10 probes, ~50-200 memory files across ~10-20 projects

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Spec-First | PASS | Spec 008 exists with acceptance scenarios |
| II. Lifecycle Governance | PASS | Script reads lifecycle metadata but does not modify it |
| III. Safe Operations | PASS | Script renames/restores memory dirs atomically; no data modification |
| IV. Documentation Currency | REQUIRED | README must document new script and usage |

## Project Structure

### Documentation (this feature)

```text
specs/008-memory-eval/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
└── tasks.md             # Phase 2 output (from /speckit-tasks)
```

### Source Code (repository root)

```text
memory/scripts/
├── sync-memory-to-obsidian.py   # Existing sync script (reference for patterns)
└── eval-memory.py               # New evaluation script

tests/
└── test_eval.py                 # Tests for scorer functions and corpus analytics
```

**Structure Decision**: Single script in existing `memory/scripts/` directory, following the same pattern as the sync script. Tests in existing `tests/` directory.

## Design Decisions

### D1: Probe Execution Model

Each probe runs as a subprocess via `claude --print -p "<prompt>" --cwd <project_dir>`. The script manages memory toggling by renaming `<project_dir>/.claude/projects/<encoded_path>/memory/` to `memory.disabled/` before the memory-off run and restoring it after, wrapped in try/finally.

Rejected: Running probes in-process (not possible, `claude` is an external CLI).

### D2: Scorer Architecture

Each probe defines a scorer function `score_<probe_name>(output: str) -> ProbeScore` that returns pass/fail/inconclusive with a reason string. Scorers are pure functions operating on the text output, making them independently testable.

Writing style scorers use regex/string matching. Workflow behavior scorers search for specific patterns (jq operators, git commands, search calls). Cross-project concept scorers check for evidence of state-reading before acting.

### D3: Corpus Analytics

Reuses the same frontmatter parsing approach as the sync script (PyYAML). Scans all `~/.claude/projects/*/memory/*.md` files, extracts frontmatter fields (`type`, `status`, `referenced-count`, `last-validated`, `last-referenced`), and aggregates into a CorpusSnapshot dataclass.

Concept files are read from `~/Obsidian/ro14nd/Claude-Memory/concepts/` for coverage stats.

### D4: Report Format

JSON output contains all raw data (probe outputs, scores, corpus snapshot, metadata). Human-readable summary is a formatted text table printed to stdout. Comparison mode loads a previous JSON and diffs the probe scores.

### D5: Memory Directory Location

The `memory/` directory to toggle is at the CC project level: `~/.claude/projects/<encoded-project-path>/memory/`. The script must resolve the encoded project path for each probe's target project directory.

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| `claude --print` behavior changes | Low | High | Pin to known flag format; test with `--help` |
| Probes pass both ways (no delta) | Medium | Medium | Expected and documented; honest reporting |
| Memory dir rename race condition | Low | Medium | try/finally restore; single-threaded execution |
| Probe output too variable to score | Medium | Medium | Conservative scorers; "inconclusive" fallback |
