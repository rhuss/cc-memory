#!/usr/bin/env bash
# register-hook.sh COMMAND: make COMMAND the SessionEnd hook that syncs memories.
#
# Replaces older versions of the hook in ~/.claude/settings.json and keeps
# everything else. The file is written only after the new content is complete;
# the previous one stays as settings.json.before-cc-memory. The hook gets a
# timeout, because Claude Code stops SessionEnd hooks without one after 1.5
# seconds.
set -euo pipefail

[[ $# -eq 1 && -n "$1" ]] || { echo "usage: register-hook.sh COMMAND" >&2; exit 2; }
SETTINGS="$HOME/.claude/settings.json"
[[ -f "$SETTINGS" ]] || { echo "ERROR: $SETTINGS not found" >&2; exit 1; }

NEW=$(jq -e --arg command "$1" '
  if type != "object" then error("not a JSON object") else . end
  | .hooks.SessionEnd = [{matcher: "", hooks: [{type: "command", command: $command, timeout: 60}]}]
      + [ (.hooks.SessionEnd // [])[]
          | .hooks = [ (.hooks // [])[]
              | select((.command // "") | (contains("sync-memory-to-obsidian") or contains("memory-plugin-development")) | not) ]
          | select(.hooks | length > 0) ]
' "$SETTINGS" 2>/dev/null) && [[ -n "$NEW" ]] || {
  echo "ERROR: $SETTINGS is not readable as JSON; it was not changed" >&2
  exit 1
}

if [[ "$(jq -S . <<<"$NEW")" == "$(jq -S . "$SETTINGS")" ]]; then
  echo "SessionEnd sync hook already registered: $1"
  exit 0
fi
cp -p "$SETTINGS" "$SETTINGS.before-cc-memory"
# Written in place, so that a linked settings.json stays a link.
printf '%s\n' "$NEW" > "$SETTINGS"
echo "SessionEnd sync hook registered: $1"
