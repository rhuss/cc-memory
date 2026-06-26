# Implementation Plan: Memory Activation & Provenance

**Branch**: `004-activation-provenance` | **Date**: 2026-06-26 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/004-activation-provenance/spec.md`

## Summary

Add activation tracking (referenced-count, last-referenced) to memory frontmatter, computed during the SessionEnd sync hook by detecting which memories were accessed. Use this data to make staleness detection smarter (protect active memories, flag unused ones earlier) and to help distill prioritize concept candidates.

## Technical Context

**Language/Version**: Bash (POSIX-compatible with bash extensions, matching existing sync script)
**Primary Dependencies**: awk, sed, date, jq (all already used by the sync script)
**Storage**: Markdown files with YAML frontmatter (existing format, new optional fields)
**Testing**: Manual acceptance testing via smoke test scenarios
**Target Platform**: macOS and Linux (both date formats already handled in the script)
**Project Type**: Claude Code plugin (skills + shell scripts + SessionEnd hook)
**Performance Goals**: Activation tracking adds less than 2 seconds to SessionEnd hook
**Constraints**: No breaking changes to existing frontmatter; backward compatible
**Scale/Scope**: ~50-100 memory files across ~10 projects

## Constitution Check

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Spec-First | PASS | Spec written and clarified before this plan |
| II. Lifecycle Governance | PASS | New fields are optional; existing lifecycle (active/questioned) unchanged |
| III. Safe Operations | PASS | Frontmatter modifications preserve existing fields; no auto-resolution of contradictions |
| IV. Documentation Currency | PASS | README and config.yaml will be updated |

**Quality Standards**:
- Shell scripts use `set -euo pipefail`: PASS (existing script already does)
- Config values overridable via env vars: PASS (new thresholds added to config.yaml)
- Sync operations idempotent: PASS (re-running with same data produces same result)
- Frontmatter modifications preserve existing fields: PASS (awk scripts preserve unmodified fields)

## Project Structure

### Documentation (this feature)

```text
specs/004-activation-provenance/
├── plan.md              # This file
├── research.md          # Research findings
├── data-model.md        # Frontmatter schema changes
└── tasks.md             # Task breakdown (via /speckit-tasks)
```

### Source Code (modified files)

```text
memory/
├── scripts/
│   └── sync-memory-to-obsidian.sh   # Main changes: activation tracking + staleness update
├── skills/
│   └── distill/
│       └── SKILL.md                  # Update: use activation data for candidate prioritization
├── knowledge/
│   └── config.yaml                   # New: activation thresholds
└── .claude-plugin/
    └── plugin.json                   # Version bump
```

## Implementation Approach

### Component 1: Activation Tracking in Sync Hook

**What**: Add a new function `track_activation()` to the sync script that runs during each SessionEnd. It detects which memories were referenced during the session and updates their `referenced-count` and `last-referenced` frontmatter fields.

**Detection method** (two sources, per spec clarification):
1. **MEMORY.md Knowledge section**: Parse each project's MEMORY.md for Knowledge entries. Each entry references a concept or insight file. The memories that are members of those concepts are considered "referenced" for this session.
2. **Session transcript scanning**: Check if the CC session transcript directory contains references to specific memory file paths (via Read tool calls). This is supplementary; MEMORY.md is the primary signal.

**Pragmatic simplification**: For the initial implementation, use MEMORY.md Knowledge entries as the sole detection source. The Knowledge section is already parsed by the sync hook (for `refresh_all_knowledge_indexes`). Transcript scanning can be added later as an enhancement without changing the data model.

**Update mechanism**: For each referenced memory file, use awk to:
- Add or increment `referenced-count` in frontmatter
- Set `last-referenced` to today's date (YYYY-MM-DD)
- Preserve all other frontmatter fields unchanged

### Component 2: Activation-Aware Staleness Detection

**What**: Modify the existing `check_staleness()` function to read activation fields and use them alongside age when deciding whether to flag a memory.

**Logic**:
1. Parse `referenced-count` and `last-referenced` from frontmatter (in addition to existing `status` and `last-validated`)
2. Compute activation score: a memory is "active" if `last-referenced` is within the last 30 days
3. Decision matrix:
   - Active memory (last-referenced within 30 days): NEVER flag as stale, regardless of age
   - Inactive memory with zero references: Flag at 60 days (tighter than current 90)
   - Inactive memory with some references but old `last-referenced`: Flag at 90 days (existing behavior)
   - No activation fields (legacy memory): Fall back to age-only 90-day threshold
4. New thresholds added to `config.yaml` under `staleness:` section

### Component 3: Distill Activation Awareness

**What**: Update the distill skill's Phase 2 (concept formation) to read activation data and use it for prioritization.

**Changes to SKILL.md**:
- In Step 1.1 (Scan the Corpus): Also parse `referenced-count` and `last-referenced` from frontmatter
- In Phase 2 (Concept Formation): Before scanning for patterns, sort/group memories by activation score. Present highly-activated memories first to the LLM for pattern detection
- Add a "High-Activation Candidates" pre-scan: memories with `referenced-count >= 5` across 3+ projects are flagged as concept candidates before the LLM does its full pattern analysis

### Component 4: Configuration

**What**: Add new configuration entries to `config.yaml`.

```yaml
staleness:
  validation_threshold_days: 90      # existing
  project_inactivity_days: 60        # existing
  inactive_no_refs_threshold_days: 60  # new: flag memories with 0 refs earlier
  active_protection_days: 30          # new: memories referenced within this window are protected
```

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Frontmatter parsing breaks on edge cases | Low | Medium | Existing awk patterns handle edge cases; new fields use same format |
| MEMORY.md Knowledge entries don't map cleanly to memory files | Medium | Low | Knowledge entries reference concept files, not memories directly; use concept membership to resolve |
| Performance overhead from scanning all MEMORY.md files | Low | Low | Already scanning these files for refresh_all_knowledge_indexes |
| Existing memories without activation fields cause errors | Low | High | All code uses fallback defaults (0 for count, empty for date) |
