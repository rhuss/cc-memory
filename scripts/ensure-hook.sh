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
  if [[ -n "$INSTALL_PATH" && -f "$INSTALL_PATH/scripts/sync-memory-to-obsidian.py" ]]; then
    HOOK_CMD="uv run $INSTALL_PATH/scripts/sync-memory-to-obsidian.py"
  elif [[ -n "$INSTALL_PATH" && -f "$INSTALL_PATH/scripts/sync-memory-to-obsidian.sh" ]]; then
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

# Check if hook is already registered with the exact current path
if jq -e ".hooks.SessionEnd[]?.hooks[]? | select(.command == \"$HOOK_CMD\")" "$SETTINGS" >/dev/null 2>&1; then
  # Remove any OTHER memory-plugin-development entries (stale versions)
  if jq -e ".hooks.SessionEnd[]?.hooks[]? | select(.command | contains(\"memory-plugin-development\")) | select(.command != \"$HOOK_CMD\")" "$SETTINGS" >/dev/null 2>&1; then
    tmp=$(mktemp)
    jq "(.hooks.SessionEnd) |= [.[] | select((.hooks[0].command | contains(\"memory-plugin-development\") | not) or .hooks[0].command == \"$HOOK_CMD\")]" "$SETTINGS" > "$tmp"
    mv "$tmp" "$SETTINGS"
    echo "Removed stale hook versions. Current hook: $HOOK_CMD"
  else
    echo "SessionEnd sync hook already registered: $HOOK_CMD"
  fi
  exit 0
fi

# Remove all old memory-related hooks (old versions, legacy path) before adding current
tmp=$(mktemp)
jq "(.hooks.SessionEnd) |= [.[] | select(.hooks[0].command | (contains(\"memory-plugin-development\") or contains(\"sync-memory-to-obsidian\")) | not)]" "$SETTINGS" > "$tmp"
mv "$tmp" "$SETTINGS"

# Add current hook entry (prepend so it runs before other SessionEnd hooks)
tmp=$(mktemp)
jq '.hooks.SessionEnd = [{"matcher": "", "hooks": [{"type": "command", "command": "'"$HOOK_CMD"'"}]}] + .hooks.SessionEnd' "$SETTINGS" > "$tmp"
mv "$tmp" "$SETTINGS"
echo "SessionEnd sync hook registered: $HOOK_CMD"
