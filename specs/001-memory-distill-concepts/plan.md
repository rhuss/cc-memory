# Implementation Plan: Memory Distillation and Concept Formation

**Branch**: `001-memory-distill-concepts` | **Date**: 2026-06-17 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/001-memory-distill-concepts/spec.md`

## Summary

Replace the stub `/memory:dream` command/skill with `/memory:distill`, a two-phase skill that first consolidates the memory corpus (dedup, merge, compress, resolve contradictions) and then forms Hofstadter-inspired concepts from cross-project structural patterns. Concepts are a new artifact type stored as markdown in the Obsidian vault. The SessionEnd hook gains corpus growth tracking to suggest distillation when needed.

## Technical Context

**Language/Version**: Bash (sync hook modifications), Claude Code Skills (SKILL.md for distillation logic)
**Primary Dependencies**: Existing cc-memory plugin infrastructure (sync hook, config.yaml, skills framework)
**Storage**: Markdown files in `~/.claude/projects/*/memory/` (source) and `~/Obsidian/ro14nd/Claude-Memory/` (synced output, configurable via config.yaml)
**Testing**: Manual validation against real memory corpus; acceptance scenarios from spec
**Target Platform**: macOS/Linux (Claude Code environments)
**Project Type**: Claude Code plugin (skills + hooks + commands)
**Performance Goals**: Distillation completes within a single Claude session without hitting context limits for corpora under ~200 memories
**Constraints**: Must work within Claude's context window; no external services or embedding infrastructure
**Scale/Scope**: Current corpus: ~40-80 memories across ~10-15 projects. Concepts: expected 5-15 after initial distillation.

## Constitution Check

*No project constitution defined (template only). Proceeding without constitution gates.*

## Project Structure

### Documentation (this feature)

```text
specs/001-memory-distill-concepts/
├── plan.md              # This file
├── spec.md              # Feature specification
├── checklists/
│   └── requirements.md  # Spec quality checklist
├── research.md          # Phase 0 output
└── data-model.md        # Phase 1 output
```

### Source Code (repository root)

```text
memory/
├── .claude-plugin/
│   └── plugin.json
├── commands/
│   ├── distill.md           # NEW: replaces dream.md
│   ├── insight.md
│   ├── lint.md
│   └── sync.md
├── knowledge/
│   └── config.yaml          # Updated: distillation threshold config
├── scripts/
│   └── sync-memory-to-obsidian.sh  # Modified: distillation suggestion tracking
└── skills/
    ├── distill/
    │   └── SKILL.md         # NEW: replaces dream/SKILL.md
    ├── insight/
    │   └── SKILL.md
    ├── lint/
    │   └── SKILL.md
    └── sync/
        └── SKILL.md
```

**Structure Decision**: The plugin is a CC plugin with skills, commands, scripts, and knowledge. No compiled code. All logic is in SKILL.md files (Claude-executed) and bash scripts (hook-executed). New files are added alongside existing ones; the dream stub is replaced by distill.

## Implementation Approach

### Component 1: Rename dream to distill

Replace the stub `dream` command and skill with `distill`. This is a clean rename with new content.

**Files to create:**
- `memory/commands/distill.md` (new command descriptor)
- `memory/skills/distill/SKILL.md` (new skill implementation)

**Files to remove:**
- `memory/commands/dream.md` (stub)
- `memory/skills/dream/SKILL.md` (stub)

### Component 2: Distill Skill (SKILL.md)

The core implementation. The SKILL.md instructs Claude to perform distillation in two phases.

**Phase 1: Consolidation**
1. Scan all memory directories: `~/.claude/projects/*/memory/*.md` (exclude MEMORY.md)
2. Filter by lifecycle status: include `active` and `questioned`, skip `retired` and `revised`
3. Read all included memories into context
4. Identify duplicates (same pattern in different words), contradictions, and verbose entries
5. For duplicates: merge automatically, mark the duplicate as `revised` with `superseded-by`
6. For contradictions: present sequentially to the user, one at a time with full context
7. For verbose entries: compress while preserving essential meaning, update `last-validated`
8. Track all actions for the summary report

**Phase 2: Concept Formation**
1. Analyze the consolidated corpus for structural patterns across 2+ projects
2. For each pattern found with 3+ supporting memories across 2+ projects:
   - Check if an existing concept already captures this pattern (read `concepts/` directory)
   - If new: create concept file with frontmatter and body sections per the schema
   - If existing: update membership list, record evolution entry
3. For each concept (new or updated):
   - Classify source memories as core/related/peripheral
   - Identify related concepts and annotate with context
4. For concept merges: if two concepts' memberships now largely overlap, suggest merge to user
5. Apply lifecycle: flag concepts below viability threshold (< 2 sources) as `questioned`
6. Track all actions for the summary report

**Phase 3: Report and Cleanup**
1. Output summary report (FR-013)
2. Trigger MOC regeneration (run sync script or update MOC directly)
3. Remove distillation suggestion from `~/.claude/MEMORY.md` if present
4. Update `.last-distill` timestamp

### Component 3: Concept File Format

Concept files live in the configured output directory under `concepts/`. The format follows the schema defined in the spec clarification:

```yaml
---
name: search-before-create
description: Pattern of searching for existing entities before creating new ones
type: concept
status: active
created: 2026-06-17
last-distilled: 2026-06-17
source-count: 4
membership-count: 4
---
```

Body sections: `## Pattern`, `## Membership`, `## Related Concepts`, `## Evolution`

### Component 4: Sync Hook Modifications

Modify `memory/scripts/sync-memory-to-obsidian.sh` to:

1. **Track corpus growth**: After sync, count files newer than `.last-distill` in the output directory. If `.last-distill` doesn't exist, skip (first distillation hasn't run yet).
2. **Suggestion threshold**: Read threshold from `knowledge/config.yaml` (new field `distillation.suggestion_threshold`, default 20).
3. **Write suggestion**: If count exceeds threshold, write/update a line in `~/.claude/MEMORY.md`:
   `- [Distillation suggested](memory-distill-suggestion.md) — {count} new memories since last run ({date})`
4. **Idempotent**: If suggestion line already exists, update it rather than duplicating.

### Component 5: MOC Integration

Modify the `generate_moc()` function in the sync script to:

1. Scan the `concepts/` directory alongside project directories and insights
2. Add a `## Concepts` section to the MOC listing each concept with its source-count and membership-count
3. Show concept status badges (same pattern as memory status badges)

### Component 6: Config Updates

Add distillation configuration to `memory/knowledge/config.yaml`:

```yaml
distillation:
  suggestion_threshold: 20
  concepts_dir: concepts
```

## Dependency Order

```
Component 6 (config) → Component 3 (concept format, no code but defines the schema)
  → Component 1 (rename dream→distill)
  → Component 2 (distill skill, the main implementation)
  → Component 4 (sync hook modifications)
  → Component 5 (MOC integration)
```

Components 4 and 5 can be done in parallel after Component 2.

## Risk Assessment

| Risk | Impact | Mitigation |
|------|--------|------------|
| Corpus too large for context window | Distillation fails | Graceful error message; spec explicitly defers chunking to brainstorm #14 |
| Concept quality varies with Claude's reasoning | Low-value concepts | Minimum viability threshold (2 sources) + lifecycle governance |
| Sync hook modification breaks existing sync | All syncs fail | Test hook changes in isolation before merging; hook already has lock mechanism |
| `~/.claude/MEMORY.md` doesn't exist yet | Suggestion write fails | Create file if absent; handle gracefully |
