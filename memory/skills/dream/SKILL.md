---
name: memory:dream
version: 0.1.0
description: |
  Consolidate and derive patterns across the memory corpus. Periodic
  reflection and consolidation of accumulated knowledge.
  STUB - not yet implemented.
allowed-tools:
  - Bash
  - Read
  - Glob
  - Grep
---

# Memory Dream (Stub)

This skill is planned but not yet implemented.

## Current State

Invoking this skill should inform the user:

```
The /memory:dream skill is not yet implemented.

Available alternatives:
  /memory:lint    - Semantic health check (contradictions, orphans, gaps)
  /memory:insight - File cross-project analysis as a persistent note

The dream skill will add: cluster detection, cross-project pattern
derivation, and automated consolidation suggestions.
```

## Planned Behavior

When implemented, the dream skill will:

1. **Scan** all active memories across `~/.claude/projects/*/memory/`
2. **Cluster** related memories by topic, technology, or pattern
3. **Derive** cross-project patterns not captured in any single memory
4. **Propose** consolidating memories or updates to existing ones
5. **File** derived insights via the insight skill
