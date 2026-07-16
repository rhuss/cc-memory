# Brainstorm: Sync Script Python Rewrite

**Date:** 2026-07-10
**Status:** spec-created (spec 007)

## Problem Framing

The `sync-memory-to-obsidian.sh` script has grown to 1852 lines with 28 functions covering frontmatter parsing, YAML manipulation, wikilink injection, MOC generation, staleness detection, activation tracking, context tagging, knowledge indexing, concept parsing, and distillation checks.

At this scale, bash's error handling model (`set -euo pipefail`) causes silent failures. A concrete example was found on 2026-07-10: the SessionEnd hook ran five times but never synced files because an error in `check_staleness` or `check_project_activity` caused the script to exit silently before reaching the sync phase. The log showed "Sync started" and "Activation" but never "Synced" or "No changed files". Running the script manually succeeded.

The script has zero tests and the frontmatter parsing relies on fragile sed/awk patterns.

## Approaches Considered

### A: Single-file Python script (Chosen)

Rewrite as `sync-memory-to-obsidian.py` with `# /// script` inline metadata declaring minimal dependencies. Functions grouped by concern within the single file. Try/except per phase so one failure doesn't kill the whole run. Python `logging` module for structured log output.

Invoked via `uv run scripts/sync-memory-to-obsidian.py` directly from the SessionEnd hook.

- Pros: Simplest distribution (one file), familiar shape, `uv run` just works, easy to diff against original, proper error handling, YAML parsing with a real library
- Cons: 1800+ lines in one file is large, no natural package boundary for tests (import via importlib)

### B: Package with module-per-phase

A `sync/` package with `frontmatter.py`, `staleness.py`, `activation.py`, `moc.py`, etc. Each module independently testable with pytest.

- Pros: Clean separation, small testable modules, easy to extend
- Cons: Needs `pyproject.toml` which contradicts the zero-install goal, more files to ship

### C: Single entrypoint with internal modules

A `.py` entrypoint with `# /// script` metadata that imports from a `sync/` package via `sys.path` manipulation.

- Pros: Keeps `uv run` model with module separation
- Cons: Hacky `sys.path` manipulation, unusual pattern

## Decision

**Approach A: Single-file Python script.** The script is complex but cohesive (one job: sync memories to Obsidian). A single well-structured file with proper error handling solves the reliability problem directly. If it outgrows one file later, refactoring into a package is straightforward.

## Key Requirements

- **1:1 functional parity** with all 28 functions in the bash script
- **Big bang rewrite**, not incremental migration
- **Minimal dependencies**: `PyYAML` or `ruamel.yaml` for frontmatter, declared via `# /// script` inline metadata
- **Phase-isolated error handling**: try/except per phase (staleness, activation, context tagging, sync, MOC, knowledge indexing) so one failure logs an error but doesn't prevent the other phases from running
- **Python `logging` module** with file-based rotation (same `~/.claude/logs/` location, 7-day retention)
- **File locking** to prevent concurrent runs (same semantics as current mkdir-based lock)
- **Hook invocation**: `uv run scripts/sync-memory-to-obsidian.py` from settings.json SessionEnd hook

## Open Questions

- Frontmatter library: `PyYAML` (simpler, well-known) vs `ruamel.yaml` (round-trip preservation of comments and formatting)
- File lock implementation: keep mkdir-based approach (portable) vs `fcntl`/`filelock` library
- Test strategy: pytest importing the script as a module via importlib, with fixtures for temporary memory directory trees
