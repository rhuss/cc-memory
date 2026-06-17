#!/usr/bin/env bash
set -euo pipefail

SETTINGS="$HOME/.claude/settings.json"

if [[ ! -f "$SETTINGS" ]]; then
  echo "FAIL: $SETTINGS not found"
  exit 1
fi

# Check for any sync hook entry
FOUND=$(jq -r '.hooks.SessionEnd[]?.hooks[]?.command // empty' "$SETTINGS" 2>/dev/null | grep -c 'sync-memory-to-obsidian' || true)

if [[ "$FOUND" -gt 0 ]]; then
  CMD=$(jq -r '.hooks.SessionEnd[]?.hooks[]?.command // empty' "$SETTINGS" 2>/dev/null | grep 'sync-memory-to-obsidian')
  echo "OK: SessionEnd sync hook is registered"
  echo "    Command: $CMD"
  if [[ -x "$CMD" ]]; then
    echo "    Script: exists and is executable"
  elif [[ -f "$CMD" ]]; then
    echo "    Script: exists but NOT executable (run: chmod +x $CMD)"
  else
    echo "    WARNING: Script not found at $CMD"
  fi
  exit 0
else
  echo "MISSING: SessionEnd sync hook not found in $SETTINGS"
  echo "    Run 'make install' to register it."
  exit 1
fi
