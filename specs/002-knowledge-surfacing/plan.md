# Implementation Plan: Knowledge Surfacing in Sessions

**Branch**: `002-knowledge-surfacing` | **Date**: 2026-06-20 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/002-knowledge-surfacing/spec.md`

## Summary

Add a `## Knowledge` section to each project's MEMORY.md that surfaces concepts, insights, and future beliefs relevant to that project. The section is written by two paths: (1) the distill skill after concept formation (Phase 3), and (2) the SessionEnd sync hook on every run. Each entry is one line with name, description, and absolute path to the knowledge file. Only project-relevant entries appear based on concept membership and insight source-projects matching.

## Technical Context

**Language/Version**: Bash (POSIX-compatible with bashisms, macOS/Linux)
**Primary Dependencies**: sed, awk, jq, yq, grep, find (standard Unix tools)
**Storage**: Markdown files on filesystem (CC memory dirs + Obsidian vault)
**Testing**: Smoke test via `/speckit-spex-smoke-test` (no automated test suite)
**Target Platform**: macOS (primary), Linux (secondary)
**Project Type**: Claude Code plugin (shell scripts + markdown skills)
**Performance Goals**: Knowledge refresh adds < 2 seconds to SessionEnd hook
**Constraints**: Memory files outside current project must use sed/awk (CC Write/Edit restriction). MEMORY.md has a 200-line budget.
**Scale/Scope**: ~60 memories across ~15 projects, ~5-50 concepts expected over time

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Spec-First | PASS | Spec written from brainstorm #16, clarified |
| II. Lifecycle Governance | PASS | Knowledge entries reference files with lifecycle status; no new status transitions introduced |
| III. Non-Destructive | PASS | Knowledge index is regenerated (idempotent replacement), never deletes source files. Memory file modifications use sed/awk per constitution. |
| IV. Documentation Currency | PASS | README must be updated with knowledge surfacing behavior |

Quality Standards:
- Shell scripts use `set -euo pipefail`: PASS (sync script already does)
- Config values overridable via env vars: PASS (vault_path, output_dir already overridable)
- Sync operations idempotent with atomic locking: PASS (existing lock mechanism)
- Frontmatter modifications preserve existing fields: N/A (no frontmatter changes in this feature)

## Project Structure

### Documentation (this feature)

```text
specs/002-knowledge-surfacing/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
└── tasks.md             # Phase 2 output (via /speckit-tasks)
```

### Source Code (repository root)

```text
memory/
├── scripts/
│   └── sync-memory-to-obsidian.sh    # MODIFY: add write_knowledge_index(), refresh_all_knowledge_indexes()
├── skills/
│   └── distill/
│       └── SKILL.md                  # MODIFY: add Phase 3 Step 3.4 to write knowledge index
├── knowledge/
│   └── config.yaml                   # No changes needed (concepts_dir already configured)
README.md                             # MODIFY: document knowledge surfacing behavior
```

**Structure Decision**: No new files created. Two existing files modified (sync script + distill skill), plus README update per constitution principle IV.

## Design

### Knowledge Index Writer (`write_knowledge_index`)

A new function in `sync-memory-to-obsidian.sh` that:

1. Scans the concepts directory (`{output_base}/{concepts_dir}/`) for all `.md` files with `type: concept` in frontmatter
2. Scans the insights directory (`{output_base}/insights/`) for all `.md` files with `type: insight` in frontmatter
3. For each knowledge file, parses membership (concepts) or source-projects (insights) to determine which CC projects it applies to
4. For each CC project directory, builds a list of relevant knowledge entries
5. Writes or replaces the `## Knowledge` section in each project's MEMORY.md

### Project Name Matching

The sync script's existing `extract_project_name()` converts CC directory names (e.g., `-Users-rhuss-Development-ai-cc-deck-cc-deck`) to short names (e.g., `cc-deck`). Concept membership uses `project/filename` format where project is the short name. The knowledge index writer uses `extract_project_name()` to match.

### MEMORY.md Section Management

The `## Knowledge` section is always placed at the end of MEMORY.md, after existing memory index entries. On each write:
1. If a `## Knowledge` section exists, remove everything from `## Knowledge` to end of file
2. Append the new `## Knowledge` section
3. This makes the operation idempotent (same input produces same output)

### Integration Points

**Distill skill (Phase 3)**: After Step 3.2 (update timestamps), add Step 3.4 that calls the knowledge index writer. This runs the full index refresh as part of distillation.

**Sync hook (main)**: Add a call to `refresh_all_knowledge_indexes` after the existing `check_distillation_needed` call. This runs on every SessionEnd, keeping knowledge entries current even without manual distillation.

### Performance Budget

The knowledge index refresh must complete within 2 seconds (spec FR-010). Expected operations:
- Read ~5-50 concept files: ~0.1s (frontmatter parsing only)
- Read ~5-20 insight files: ~0.05s
- Match against ~15-30 project directories: ~0.1s
- Write ~15-30 MEMORY.md files: ~0.5s
- Total estimated: ~0.8s (well within budget)
