# Deep Review Findings: 009-eval-v2-concept-triggers

**Date:** 2026-07-20
**Review Type:** Multi-perspective deep review (5 perspectives, sequential)
**External Tools:** All disabled (coderabbit=false, copilot=false, codex=false)

## Changed Files

1. `CLAUDE.md` (trigger activation instruction)
2. `memory/scripts/eval-memory.py` (fixture creation, layer toggling, synthetic probes)
3. `memory/scripts/sync-memory-to-obsidian.py` (trigger phrase in Knowledge entries)
4. `README.md` (documentation updates)
5. `tests/test_eval.py` (comprehensive tests for new features)
6. `tests/test_sync.py` (tests for trigger generation)

## Findings

### FINDING-1

- **ID:** FINDING-1
- **Severity:** Minor
- **Confidence:** 85
- **File:** `memory/scripts/eval-memory.py`
- **Line:** 2119
- **Category:** correctness
- **Source Agent:** correctness-review
- **Description:** Redundant `elif args.layer != "all"` condition. When argparse constrains `--layer` to choices `["none", "project", "concept", "all"]`, the elif branch is always entered when the if branch (`args.layer == "all"`) is not taken. A bare `else` would be clearer.
- **Rationale:** While functionally correct (argparse prevents invalid values from reaching this code), the redundant negation makes the code harder to read and suggests there might be a third branch that was forgotten.
- **Fix:** Replace `elif args.layer != "all":` with `else:` on line 2119.
- **Resolution:** not-fixed (Minor severity, does not block gate)

## Summary

| Severity | Count |
|----------|-------|
| Critical | 0 |
| Important | 0 |
| Minor | 1 |
| Notable | 0 |

## Gate Result

**PASS** (Critical + Important = 0)

## Review Perspectives Executed

1. **Correctness** - Logical errors, spec violations, data flow issues. Result: 1 Minor finding.
2. **Architecture & Idioms** - Design patterns, separation of concerns, Python idioms. Result: 0 findings.
3. **Security** - Path traversal, injection, sensitive data exposure. Result: 0 findings.
4. **Production Readiness** - Error handling, logging, performance, idempotency. Result: 0 findings.
5. **Test Quality** - Coverage gaps, mock strategy, edge case testing. Result: 0 findings.
