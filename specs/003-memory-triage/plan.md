# Implementation Plan: Memory Triage Command

**Branch**: `003-memory-triage` | **Date**: 2026-06-22 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/003-memory-triage/spec.md`

## Summary

Add a `/memory:triage` command that provides an inbox-zero workflow for questioned memories. Two-pass processing: auto-revalidate perpetual feedback memories, then interactively triage the rest. Auto-syncs to Obsidian after completion.

## Technical Context

**Language/Version**: Markdown skill file (Claude Code skill), Bash for file operations
**Primary Dependencies**: Claude Code skill system, AskUserQuestion tool, sed/rm via Bash
**Storage**: Memory files in `~/.claude/projects/*/memory/*.md`, frontmatter YAML
**Testing**: Interactive smoke test against real memory corpus
**Target Platform**: Claude Code CLI (macOS/Linux)
**Project Type**: Claude Code plugin (skill-based)
**Performance Goals**: Triage 15 memories in under 2 minutes
**Constraints**: Memory files span multiple project directories; must use Bash for cross-project file operations
**Scale/Scope**: Typical corpus of 50-70 memories, 0-20 questioned at any time

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Spec-First | PASS | Spec created before implementation |
| II. Lifecycle Governance | PASS | Constitution v1.1.0 updated to delete-not-tombstone policy |
| III. Safe Operations | PASS | Uses sed for modifications, rm for deletions, user confirmation for interactive items |
| IV. Documentation Currency | PENDING | README must be updated after implementation |

## Project Structure

### Documentation (this feature)

```text
specs/003-memory-triage/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
└── tasks.md             # Phase 2 output
```

### Source Code (repository root)

```text
memory/
├── commands/
│   └── triage.md          # NEW: command definition (slash command entry point)
├── skills/
│   └── triage/
│       └── SKILL.md       # NEW: triage skill implementation
└── scripts/
    └── sync-memory-to-obsidian.sh  # EXISTING: invoked after triage
```

**Structure Decision**: Follows the existing plugin pattern. Commands in `memory/commands/` define the slash command entry point. Skills in `memory/skills/` contain the detailed execution instructions. No new scripts needed; the skill orchestrates Bash commands directly.

## Complexity Tracking

No constitution violations. No complexity justifications needed.
