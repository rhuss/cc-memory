---
name: memory:sync
version: 0.2.0
description: |
  Sync CC memories to Obsidian vault with frontmatter transformation,
  wikilink injection, and MOC generation. Runs the same pipeline as the
  SessionEnd hook but on demand.
allowed-tools:
  - Bash
  - Read
---

# Memory Sync Skill

Execute the memory sync pipeline that synchronizes CC memory files to the memory vault.

## Hook Health Check

Before running the sync, verify that the SessionEnd hook is correctly registered and points to the current plugin version. Run this check silently and only report problems.

```bash
EXPECTED_HOOK="uv run ${CLAUDE_PLUGIN_ROOT}/scripts/sync-memory-to-obsidian.py"
SETTINGS="$HOME/.claude/settings.json"

HOOK_OK=true
HOOK_MSG=""

if [[ ! -f "$SETTINGS" ]]; then
  HOOK_OK=false
  HOOK_MSG="~/.claude/settings.json not found"
elif ! jq -e ".hooks.SessionEnd[]?.hooks[]? | select(.command == \"$EXPECTED_HOOK\")" "$SETTINGS" >/dev/null 2>&1; then
  # Current version not registered. Check if any memory hook exists at all.
  OLD_HOOK=$(jq -r '.hooks.SessionEnd[]?.hooks[]?.command // empty' "$SETTINGS" 2>/dev/null | grep "sync-memory-to-obsidian" | head -1)
  if [[ -n "$OLD_HOOK" ]]; then
    HOOK_OK=false
    HOOK_MSG="SessionEnd hook points to a different version: $OLD_HOOK (expected: $EXPECTED_HOOK)"
  else
    HOOK_OK=false
    HOOK_MSG="No SessionEnd hook registered"
  fi
fi
```

If the hook is not OK, report the problem and offer to fix it:

```
**Warning: SessionEnd hook needs attention.**
$HOOK_MSG

The sync will run now, but automatic syncing at session end will not work
until the hook is fixed. Run `make install` from the cc-memory repo, or
allow me to fix it now.
```

If the user agrees to fix (or does not object), run the fix:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/register-hook.sh" "$EXPECTED_HOOK"
```

The script replaces older versions of the hook, keeps everything else in the file, and leaves the previous file as `settings.json.before-cc-memory`. When it reports an error, show it and change nothing by hand.

If the hook is OK, say nothing. Proceed to execution.

## Execution

Run the sync script from this plugin's directory. If `${CLAUDE_PLUGIN_ROOT}` was not replaced with a path when this skill loaded, use this skill's base directory instead: the script is `<base directory>/../../scripts/sync-memory-to-obsidian.py`. Never locate it with `find ~/.claude`: the plugin cache keeps copies of older plugin versions, and an old script writes vault folders under outdated project names.

For a normal incremental sync:
```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/sync-memory-to-obsidian.py"
```

If the user passed `--force`, copy every memory again:
```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/sync-memory-to-obsidian.py" --force
```

## Post-Sync

After the script completes, report:
- Number of files synced (from script output)
- Any staleness warnings produced
- Whether the MOC was updated
