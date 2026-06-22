# Research: Memory Triage Command

## R1: Frontmatter Parsing in Bash

**Decision**: Use `sed`/`awk` for frontmatter field extraction from memory files.

**Rationale**: The skill itself runs as Claude Code instructions (not a script), so Claude parses frontmatter by reading files. However, bulk operations (revalidation, deletion) across `~/.claude/projects/*/memory/*.md` must use Bash because CC restricts Write/Edit to the current project. The existing distill and lint skills use the same approach.

**Alternatives considered**:
- `yq` for YAML parsing: overkill for flat key-value frontmatter, adds a dependency
- Python script: unnecessary complexity for sed one-liners

## R2: Auto-Resolution Heuristic

**Decision**: Type-based classification with time-sensitive keyword blocklist.

**Rationale**: A memory is "perpetual feedback" if:
1. Its `type` field is `feedback` (checked top-level first, then `metadata.type`)
2. Its body does NOT contain time-sensitive indicators

**Time-sensitive indicator patterns** (substring matching, case-insensitive):
- Version patterns: matches like `v2`, `3.x`, `v1.0`, version numbers with dots
- Date patterns: 4-digit year patterns like `2026`, `2025`
- Project-state phrases: "current sprint", "after the migration", "before the release", "this quarter", "next month", "temporary", "until we"

**Alternatives considered**:
- LLM-based classification per memory: too slow for a triage tool meant to be fast
- Whitelist approach (only auto-resolve known-safe patterns): too restrictive, would miss most feedback

## R3: Sync Script Invocation

**Decision**: Locate sync script via `find`, invoke with Bash.

**Rationale**: The sync script location varies:
- Plugin directory: `~/.claude/plugins/cache/*/memory/*/scripts/sync-memory-to-obsidian.sh`
- Hook location: `~/.claude/hooks/sync-memory-to-obsidian.sh`

Use the same discovery pattern as the distill skill:
```bash
SYNC_SCRIPT="$(find ~/.claude -path '*/memory/*/scripts/sync-memory-to-obsidian.sh' 2>/dev/null | head -1)"
if [[ -z "$SYNC_SCRIPT" ]]; then
  SYNC_SCRIPT="$HOME/.claude/hooks/sync-memory-to-obsidian.sh"
fi
```

## R4: Interactive Triage UX

**Decision**: Use AskUserQuestion tool with 3 options per memory.

**Rationale**: AskUserQuestion provides a structured prompt with labeled options. For each memory:
- Show context as the question text (name, project, description, reason, preview)
- Options: "Keep", "Delete", "Show full content"
- If "Show" is selected, display the body then re-prompt with just "Keep" and "Delete"

This matches the CC interaction model and avoids free-text parsing.

## R5: Cross-Project File Modification

**Decision**: Use `sed -i` for status/date updates, `rm` for deletions.

**Rationale**: Memory files live under `~/.claude/projects/*/memory/`, which is outside the current project's scope. CC's Write/Edit tools are restricted to the current project directory. Bash commands have no such restriction.

Specific sed patterns needed:
- Revalidate: `sed -i '' 's/^status: questioned$/status: active/' "$file"` and update `last-validated`
- Remove questioned-reason: `sed -i '' '/^questioned-reason:/d' "$file"`

macOS requires `sed -i ''` (empty backup extension). Linux uses `sed -i` without the empty string. Detect platform first.
