---
description: Run semantic health check across all CC memories
argument-hint: ""
---

# /memory:lint - Memory Lint

Run a semantic health check across all Claude Code memories. Surfaces contradictions, orphans, and gaps that automated staleness detection cannot catch.

## Usage

```
/memory:lint
```

## What This Does

Scans all `~/.claude/projects/*/memory/*.md` files and analyzes for:

1. **Contradictions**: Two memories making opposing claims about the same subject
2. **Orphans**: Memories with no connections in either direction
3. **Gaps**: Topics referenced across multiple memories without a consolidating memory

## Output

A detailed report directly in the session (not written to disk) with findings organized by type, links to relevant files, and actionable suggestions.

## Invoke Skill

Use the **lint** skill.
