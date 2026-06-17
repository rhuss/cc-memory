---
description: Sync CC memories to Obsidian vault
argument-hint: "[--force]"
---

# /memory:sync - Memory Sync

Manually trigger synchronization of CC memory files to the Obsidian vault.

## Usage

```
/memory:sync          # Incremental sync (only changed files)
/memory:sync --force  # Full sync (ignore last-sync timestamp)
```

## What This Does

Runs the sync pipeline that normally executes at session end:
1. Scans all `~/.claude/projects/*/memory/*.md` files
2. Transforms CC frontmatter to Obsidian format
3. Injects wikilinks by scanning the vault for matching notes
4. Generates/updates the MOC (Map of Content) index
5. Performs staleness detection (90-day validation, 60-day project inactivity)

## When to Use

- After bulk memory edits to see results immediately
- To verify sync is working after plugin installation
- To force a full resync after vault changes

## Invoke Skill

Use the **sync** skill with any provided arguments.
