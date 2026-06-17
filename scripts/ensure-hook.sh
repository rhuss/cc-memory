#!/usr/bin/env bash
set -euo pipefail

SETTINGS="$HOME/.claude/settings.json"
INSTALLED="$HOME/.claude/plugins/installed_plugins.json"
OLD_HOOK="$HOME/.claude/hooks/sync-memory-to-obsidian.sh"

if [[ ! -f "$SETTINGS" ]]; then
  echo "ERROR: $SETTINGS not found"
  exit 1
fi

# Resolve the actual plugin install path from installed_plugins.json
HOOK_CMD=""
if [[ -f "$INSTALLED" ]]; then
  INSTALL_PATH=$(jq -r '.plugins["memory@memory-plugin-development"]?[0]?.installPath // empty' "$INSTALLED" 2>/dev/null)
  if [[ -n "$INSTALL_PATH" && -f "$INSTALL_PATH/scripts/sync-memory-to-obsidian.sh" ]]; then
    HOOK_CMD="$INSTALL_PATH/scripts/sync-memory-to-obsidian.sh"
  fi
fi

# Fallback to old hook location if plugin path not found
if [[ -z "$HOOK_CMD" ]]; then
  if [[ -f "$OLD_HOOK" ]]; then
    HOOK_CMD="$OLD_HOOK"
    echo "Warning: Plugin install path not found, falling back to $OLD_HOOK"
  else
    echo "ERROR: Cannot find sync script at plugin install path or $OLD_HOOK"
    exit 1
  fi
fi

# Check if hook is already registered (either old or new path)
if jq -e ".hooks.SessionEnd[]?.hooks[]? | select(.command == \"$HOOK_CMD\")" "$SETTINGS" >/dev/null 2>&1; then
  echo "SessionEnd sync hook already registered: $HOOK_CMD"
  exit 0
fi

# Check for old hook path and update it
if jq -e ".hooks.SessionEnd[]?.hooks[]? | select(.command == \"$OLD_HOOK\")" "$SETTINGS" >/dev/null 2>&1; then
  if [[ "$HOOK_CMD" != "$OLD_HOOK" ]]; then
    echo "Updating hook path from $OLD_HOOK to $HOOK_CMD"
    tmp=$(mktemp)
    jq "(.hooks.SessionEnd[].hooks[] | select(.command == \"$OLD_HOOK\")).command = \"$HOOK_CMD\"" "$SETTINGS" > "$tmp"
    mv "$tmp" "$SETTINGS"
    echo "Hook path updated."
    exit 0
  else
    echo "SessionEnd sync hook already registered: $HOOK_CMD"
    exit 0
  fi
fi

# Add new hook entry (prepend so it runs before other SessionEnd hooks)
tmp=$(mktemp)
jq '.hooks.SessionEnd = [{"hooks": [{"type": "command", "command": "'"$HOOK_CMD"'"}]}] + .hooks.SessionEnd' "$SETTINGS" > "$tmp"
mv "$tmp" "$SETTINGS"
echo "SessionEnd sync hook registered: $HOOK_CMD"
