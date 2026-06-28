# Implementation Plan: Context-Aware Knowledge Surfacing

**Branch**: `006-context-aware-surfacing` | **Date**: 2026-06-28 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/006-context-aware-surfacing/spec.md`

## Summary

Add context-aware hints to knowledge entries in MEMORY.md so Claude can filter relevant concepts based on the current task. Context tags are derived from session activity types (detected via skill invocations in transcripts) and accumulated on individual memories, then aggregated to concept level during distillation. The sync hook writes context hints as parenthetical annotations in knowledge entries.

## Technical Context

**Language/Version**: Bash (POSIX-compatible with bash extensions, matching existing sync script)
**Primary Dependencies**: awk, sed, date, jq (all already used by the sync script)
**Storage**: Markdown files with YAML frontmatter (existing format, new optional fields)
**Testing**: Manual acceptance testing via smoke test scenarios
**Target Platform**: macOS and Linux (both date formats already handled in the script)
**Project Type**: Claude Code plugin (skills + shell scripts + SessionEnd hook)
**Performance Goals**: Context detection and tagging adds less than 1 second to SessionEnd hook
**Constraints**: No breaking changes to existing frontmatter; backward compatible
**Scale/Scope**: ~50-100 memory files across ~10 projects, ~5 concepts

## Constitution Check

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Spec-First | PASS | Spec written, clarified, and reviewed before this plan |
| II. Lifecycle Governance | PASS | New `contexts` field is optional; existing lifecycle (active/questioned) unchanged |
| III. Safe Operations | PASS | Frontmatter modifications preserve existing fields; context tagging is additive only |
| IV. Documentation Currency | PASS | README and config.yaml will be updated |

**Quality Standards**:
- Shell scripts use `set -euo pipefail`: PASS (existing script already does)
- Config values overridable via env vars: PASS (new config entries will support env var overrides)
- Sync operations idempotent: PASS (re-running with same data produces same result)
- Frontmatter modifications preserve existing fields: PASS (awk scripts preserve unmodified fields)

## Project Structure

### Documentation (this feature)

```text
specs/006-context-aware-surfacing/
├── plan.md              # This file
├── research.md          # Research findings
├── data-model.md        # Frontmatter schema changes
└── tasks.md             # Task breakdown (via /speckit-tasks)
```

### Source Code (modified files)

```text
memory/
├── scripts/
│   └── sync-memory-to-obsidian.sh   # Main changes: context detection, tagging, knowledge entry format
├── skills/
│   └── distill/
│       └── SKILL.md                  # Update: aggregate memory contexts into concept contexts
├── knowledge/
│   └── config.yaml                   # New: contexts section with vocabulary and skill mapping
└── .claude-plugin/
    └── plugin.json                   # Version bump
```

## Implementation Approach

### Component 1: Activity Type Detection in Sync Hook

**What**: Add a new function `detect_activity_type()` to the sync script that determines what kind of work the current session involved. This runs during each SessionEnd, before activation tracking.

**Detection method** (per spec clarification):
- Parse skill invocations from the session context. The sync hook already has access to the project directory and can check which skills were invoked.
- Map each skill invocation to an activity type using a configurable lookup table in `config.yaml`.
- If no skills match or transcript is unavailable, default to "general" (which is NOT added to contexts, effectively skipping context tagging).

**Pragmatic simplification**: For the initial implementation, use a simple pattern-matching approach on the skill names found in the session. The mapping table in config.yaml provides extensibility without code changes.

### Component 2: Context Tagging on Memory Files

**What**: Extend the `track_activation()` function (or add a companion `tag_contexts()` function) to update the `contexts` field on referenced memory files.

**Update mechanism**: For each referenced memory file, use awk to:
- Parse the existing `contexts` YAML list from frontmatter
- Append the detected activity type if not already present
- Cap the list at 8 entries (drop the first/oldest entry when adding a new one)
- Preserve all other frontmatter fields unchanged

**Integration point**: This runs immediately after `update_activation_fields()` within the `track_activation()` flow, so both activation and context data are updated in a single pass per file.

### Component 3: Context Hints in Knowledge Entries

**What**: Modify the `build_knowledge_entries()` function to read the `contexts` field from concept and insight frontmatter and append it as a parenthetical hint.

**Current format**: `- [name](path) — description`
**New format**: `- [name](path) — description (when: tag1, tag2)`

**Logic**:
1. Parse `contexts` field from concept/insight frontmatter (new field, parsed alongside existing `name` and `description`)
2. If `contexts` is non-empty: sort alphabetically, take first 5, format as `(when: tag1, tag2, ...)`
3. If `contexts` is empty or absent: write entry in existing format (no hint)
4. Append the hint to the knowledge entry line

### Component 4: Distill Context Aggregation

**What**: Update the distill skill's Phase 2 to aggregate member memory contexts into concept-level context tags.

**Changes to SKILL.md**:
- In Step 2.3 (Create Concept Files) and Step 2.6 (Concept Evolution): After determining membership, collect `contexts` from all member memories
- Apply frequency-based union: keep tags appearing in ≥2 member memories (or all tags for concepts with <3 members)
- Merge with any existing manually-set `contexts` on the concept
- Write the resulting `contexts` list to concept frontmatter

### Component 5: Configuration

**What**: Add new configuration entries to `config.yaml`.

```yaml
contexts:
  vocabulary:
    - writing
    - debugging
    - reviewing
    - implementing
    - configuring
    - planning
    - researching
    - refactoring
  skill_mapping:
    "blog:": writing
    "copyedit:": reviewing
    "prose:": writing
    "code-review": reviewing
    "simplify": refactoring
    "systematic-debugging": debugging
    "speckit-spex": planning
    "speckit-implement": implementing
    "speckit-plan": planning
    "rosa:": configuring
    "deep-research": researching
  max_tags_per_memory: 8
  max_tags_per_entry: 5
```

### Component 6: Obsidian Sync Integration

**What**: Extend the `transform_frontmatter()` function to pass through the `contexts` field when converting memory frontmatter to Obsidian format.

**Changes**:
- Parse `contexts` from source memory frontmatter (alongside existing `referenced-count`, `last-referenced`, etc.)
- Output `contexts` list in Obsidian frontmatter format

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Frontmatter parsing breaks on YAML lists | Medium | Medium | Use simple line-by-line parsing for `contexts` list (same approach as existing list parsing in concept files) |
| Skill detection produces noisy/wrong activity types | Medium | Low | Default to no-op when uncertain; controlled vocabulary prevents garbage tags |
| Performance regression from additional frontmatter writes | Low | Low | Context tagging piggybacks on existing activation tracking pass |
| Existing memories without contexts field cause errors | Low | High | All code uses fallback defaults (empty list); no contexts = no hint |
| Knowledge entry format change breaks MEMORY.md parsing | Low | Medium | MEMORY.md Knowledge section is written by sync, not parsed by other tools; format is for human/LLM consumption only |
