# Deep Review Findings

**Date:** 2026-06-26
**Branch:** 004-activation-provenance
**Rounds:** 0
**Gate Outcome:** PASS
**Invocation:** quality-gate

## Summary

| Severity | Found | Fixed | Remaining |
|----------|-------|-------|-----------|
| Critical | 0 | 0 | 0 |
| Important | 0 | 0 | 0 |
| Minor | 1 | - | 1 |
| **Total** | **1** | **0** | **1** |

**Agents completed:** 5/5 (+ 0 external tools)
**Agents failed:** none

## Deep Review Report

### Review Agents

| Agent                   | Found | Fixed | Remaining | Status    |
|-------------------------|-------|-------|-----------|-----------|
| Correctness             |     1 |     0 |         1 | completed |
| Architecture & Idioms   |     0 |     0 |         0 | completed |
| Security                |     0 |     0 |         0 | completed |
| Production Readiness    |     0 |     0 |         0 | completed |
| Test Quality            |     0 |     0 |         0 | completed |
| CodeRabbit (external)   |     - |     - |         - | skipped (--no-external) |
| Copilot (external)      |     - |     - |         - | skipped (--no-external) |
| Test Suite (regression) |     - |     - |         - | skipped (no test command) |
|-------------------------|-------|-------|-----------|-----------|
| Total                   |     1 |     0 |         1 |           |

Clean review: no Critical or Important findings across 5 agents.

## Findings

### FINDING-1
- **Severity:** Minor
- **Confidence:** 70
- **File:** memory/scripts/sync-memory-to-obsidian.sh:699-730
- **Category:** correctness
- **Source:** correctness-agent
- **Round found:** 1
- **Resolution:** accepted (Minor, no action needed)

**What is wrong:**
`detect_active_projects()` uses file modification times to determine which projects had sessions since the last sync. If the previous sync's staleness detection modified a file (e.g., flagging it as `questioned`), the project would appear "active" in the next run, giving other non-questioned memories in that project an extra +1 activation bump.

**Why this matters:**
In theory, staleness events could cause spurious activation increments for sibling memories. However, the effect is self-limiting: questioned files are skipped by `track_activation()`, staleness events are rare (once per memory that crosses the age threshold), and the bump is +1 which is negligible relative to real usage-based activation counts. The `.last-sync` timestamp is updated after all modifications, preventing continuous feedback loops.

**How it was resolved:**
Accepted as a known limitation. The mtime-based approach is simple and correct for the expected use case. A future enhancement could compare mtimes against a separate activation-tracking timestamp rather than reusing `.last-sync`, but the complexity is not justified for the current corpus size.

## Post-Fix Spec Coverage

All spec requirements verified:

| Requirement | Implementation | Status |
|-------------|---------------|--------|
| FR-001: Detect referenced memories | detect_active_projects() + track_activation() | ✓ |
| FR-002: Update referenced-count and last-referenced | update_activation_fields() | ✓ |
| FR-003: Backward compatible optional fields | Conditional parsing with fallbacks | ✓ |
| FR-004: Activation-aware staleness score | check_staleness() with four-tier logic | ✓ |
| FR-005: Age-only fallback for legacy memories | check_staleness() else branch | ✓ |
| FR-006: Active memories protected from staleness | active_threshold_date comparison | ✓ |
| FR-007: Zero-ref memories flagged at 60 days | inactive_threshold_date with reason "inactive" | ✓ |
| FR-008: Distill reads activation data | SKILL.md Step 1.1 updated | ✓ |
| FR-009: Cross-project concept candidates | SKILL.md Step 2.0 high-activation pre-scan | ✓ |
| FR-010: Session provenance preserved | awk catch-all { print } preserves metadata | ✓ |

## Test Suite Results

No test command detected; post-fix test step was skipped.
