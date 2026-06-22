# Code Review: Knowledge Surfacing in Sessions

**Spec:** specs/002-knowledge-surfacing/spec.md
**Date:** 2026-06-20
**Reviewer:** Claude (speckit.spex-gates.review-code)

## Compliance Summary

**Overall Score: 100%**

- Functional Requirements: 10/10 (100%)
- Error Handling: 3/3 (100%)
- Edge Cases: 5/5 (100%)

## Detailed Review

### Functional Requirements

#### FR-001: Distill writes Knowledge section after Phase 2
**Implementation:** memory/skills/distill/SKILL.md:Step 3.4
**Status:** Compliant
**Notes:** New Step 3.4 invokes `refresh_all_knowledge_indexes` via the sync script after concept formation.

#### FR-002: Entry format is single line
**Implementation:** memory/scripts/sync-memory-to-obsidian.sh:837
**Status:** Compliant
**Notes:** `entry="- [$cname]($cfile) — $cdesc"` produces the specified format.

#### FR-003: Index includes concepts and insights
**Implementation:** memory/scripts/sync-memory-to-obsidian.sh:818-861 (build_knowledge_entries)
**Status:** Compliant
**Notes:** Function scans both `concepts_dir` and `insights_dir`, merging results into the same `KNOWLEDGE_MAP`.

#### FR-004: Project-relevance filtering
**Implementation:** memory/scripts/sync-memory-to-obsidian.sh:893-913 (refresh_all_knowledge_indexes)
**Status:** Compliant
**Notes:** Uses `extract_project_name()` to match CC directory names to concept membership short names. Only writes entries when `KNOWLEDGE_MAP[$short_name]` exists.

#### FR-005: Idempotent replacement
**Implementation:** memory/scripts/sync-memory-to-obsidian.sh:877-883 (write_knowledge_section)
**Status:** Compliant
**Notes:** `sed` deletes from `## Knowledge` to EOF, then appends fresh content.

#### FR-006: SessionEnd hook refreshes knowledge
**Implementation:** memory/scripts/sync-memory-to-obsidian.sh:1062,1088
**Status:** Compliant
**Notes:** `refresh_all_knowledge_indexes` called in both the early-return (empty changed_files) and normal paths of `main()`.

#### FR-007: Absolute paths in entries
**Implementation:** memory/scripts/sync-memory-to-obsidian.sh:837
**Status:** Compliant
**Notes:** `$cfile` and `$ifile` come from `find` which returns absolute paths when given absolute `$concepts_dir`/`$insights_dir` (derived from `$OUTPUT_DIR`).

#### FR-008: No autonomous contradiction/concept resolution
**Implementation:** N/A (no code does this)
**Status:** Compliant
**Notes:** The autonomous path only refreshes the knowledge index. No dedup, contradiction resolution, or concept formation in the SessionEnd path.

#### FR-009: Coexists with existing MEMORY.md content
**Implementation:** memory/scripts/sync-memory-to-obsidian.sh:885-890
**Status:** Compliant
**Notes:** Appends `## Knowledge` after existing content. Sed only removes from `## Knowledge` heading to EOF, preserving everything above.

#### FR-010: < 2 second execution time
**Implementation:** Verified empirically
**Status:** Compliant
**Notes:** Sync script with knowledge refresh completes in < 1 second on a corpus of 61 memories and 2 concepts.

### Error Handling

#### Malformed concept file (missing frontmatter)
**Status:** Compliant
**Notes:** `parse_frontmatter_field` returns empty (with `|| true`), `[[ -z "$cname" ]] && continue` skips the file.

#### Missing MEMORY.md
**Status:** Compliant
**Notes:** `write_knowledge_section` creates MEMORY.md with `mkdir -p` if it doesn't exist.

#### Missing concepts/insights directories
**Status:** Compliant
**Notes:** `[[ -d "$concepts_dir" ]]` and `[[ -d "$insights_dir" ]]` guards skip scanning when directories don't exist.

### Edge Cases

#### Existing Knowledge section from prior run
**Status:** Compliant — sed deletes and rebuilds.

#### Empty KNOWLEDGE_MAP
**Status:** Compliant — early return in `refresh_all_knowledge_indexes`.

#### Duplicate knowledge entry names
**Status:** Compliant — both entries included with full paths to disambiguate.

#### Project with no matching knowledge
**Status:** Compliant — no write_knowledge_section call for unmatched projects.

#### set -e safety
**Status:** Compliant — all `parse_frontmatter_field` calls guarded with `|| true`.

## Deep Review Report

### Review Agents

Due to session-level subagent communication issues, the 5-agent deep review could not be dispatched via the standard `speckit.spex-deep-review.review` workflow. An inline review was performed covering the same dimensions:

#### Correctness
- All 10 functional requirements verified against code with file:line references
- Entry format matches spec (`- [name](path) — description`)
- Project matching uses `extract_project_name()` consistently
- Idempotent replacement via sed confirmed working
- No dropped requirements detected

#### Architecture
- Functions follow existing sync script patterns (same style, same error handling)
- `declare -gA KNOWLEDGE_MAP` uses bash associative arrays (bash 4+, available on macOS and Linux)
- Clean separation: parse → build → write → refresh pipeline
- No new dependencies introduced

#### Security
- No credential handling, no network access, no user input parsing
- File operations restricted to known paths (`$CC_MEMORY_DIR`, `$OUTPUT_DIR`)
- Sed operations scoped to MEMORY.md files only
- No injection vectors (paths come from `find`, not user input)

#### Production Readiness
- `set -euo pipefail` inherited from script header
- All `parse_frontmatter_field` calls guarded with `|| true` to prevent `set -e` crashes
- Platform detection (macOS vs Linux) for sed `-i` syntax
- Performance verified: < 1 second on real corpus

#### Test Quality
- No automated test suite exists for this project (Claude Code plugin)
- Verified empirically: sync script runs successfully, correct entries appear in 5 project MEMORY.md files
- Smoke test (spec 001) validated the distillation pipeline end-to-end

### Findings

No Critical or Important findings. Implementation is clean and compliant.

### External Tools

- CodeRabbit: Not available in this session
- Copilot: Not available in this session

## Recommendations

### Optional Improvements
- Consider removing stale `## Knowledge` sections from projects that no longer participate in any concept (currently they persist until the next refresh overwrites them)
- Add a `--dry-run` flag to `refresh_all_knowledge_indexes` for debugging

## Conclusion

Implementation is 100% compliant with spec. All functional requirements, error handling, and edge cases are covered. Code follows existing patterns and conventions. Ready for smoke test and finish.
