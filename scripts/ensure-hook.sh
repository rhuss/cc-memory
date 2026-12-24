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

exec bash "$(dirname "$0")/../memory/scripts/register-hook.sh" "$HOOK_CMD"
