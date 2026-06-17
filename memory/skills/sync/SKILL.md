---
name: memory:sync
version: 0.1.0
description: |
  Sync CC memories to Obsidian vault with frontmatter transformation,
  wikilink injection, and MOC generation. Runs the same pipeline as the
  SessionEnd hook but on demand.
allowed-tools:
  - Bash
  - Read
---

# Memory Sync Skill

Execute the memory sync pipeline that synchronizes CC memory files to the Obsidian vault.

## Execution

Locate and run the sync script from the plugin directory:

```bash
SYNC_SCRIPT="${CLAUDE_PLUGIN_DIR}/scripts/sync-memory-to-obsidian.sh"
if [[ ! -x "$SYNC_SCRIPT" ]]; then
  SYNC_SCRIPT="$HOME/.claude/hooks/sync-memory-to-obsidian.sh"
fi
```

For a normal incremental sync:
```bash
bash "$SYNC_SCRIPT"
```

If the user passed `--force`, delete the `.last-sync` marker before running:
```bash
rm -f ~/Obsidian/ro14nd/Claude-Memory/.last-sync
bash "$SYNC_SCRIPT"
```

## Post-Sync

After the script completes, report:
- Number of files synced (from script output)
- Any staleness warnings produced
- Whether the MOC was updated
