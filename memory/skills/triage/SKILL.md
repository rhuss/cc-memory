---
name: memory:triage
version: 0.1.0
description: |
  Inbox-zero workflow for questioned memories. Two-pass processing:
  auto-revalidate perpetual feedback, interactively triage the rest,
  then sync to Obsidian.
allowed-tools:
  - Bash
  - Read
  - AskUserQuestion
---

# Memory Triage

Fast inbox-zero triage for questioned memories. Two passes: auto-resolve perpetual feedback, then interactive review for the rest. Syncs to Obsidian when done.

## Step 1: Scan Corpus

Find all questioned memories across all projects:

```bash
find ~/.claude/projects -path '*/memory/*.md' ! -name 'MEMORY.md' -exec grep -l '^status: questioned' {} \; 2>/dev/null
```

For each file found, extract frontmatter fields using grep/sed:
- `name`: `grep '^name:' "$file" | head -1 | sed 's/^name: *//'`
- `description`: `grep '^description:' "$file" | head -1 | sed 's/^description: *//' | sed 's/^"//' | sed 's/"$//'`
- `type`: Check top-level `type:` first, then `metadata.type:` via `grep -A1 'metadata:' "$file" | grep 'type:' | sed 's/.*type: *//'`
- `questioned-reason`: `grep '^questioned-reason:' "$file" | head -1 | sed 's/^questioned-reason: *//'`
- `project`: Extract from directory path: `echo "$file" | sed 's|.*/projects/-Users-rhuss-||; s|/memory/.*||' | sed 's|-|/|g' | rev | cut -d/ -f1 | rev`

Build an in-memory list of all questioned memories with these fields plus the full file path.

If no questioned memories are found, output:

```
No questioned memories found. Inbox zero!
```

Then stop (skip all remaining steps).

## Step 2: Auto-Resolution Pass

For each questioned memory, classify it:

**Auto-resolvable** if ALL of these are true:
1. Type is `feedback`
2. Body content does NOT contain any time-sensitive indicators (case-insensitive substring match):
   - Version patterns: `v1`, `v2`, `v3`, `v4`, `v5`, `1.x`, `2.x`, `3.x`, `.0.`
   - Year patterns: `2024`, `2025`, `2026`, `2027`
   - Temporal phrases: `current sprint`, `after the migration`, `before the release`, `this quarter`, `next month`, `temporary`, `until we`, `for now`

**Needs review** if any of these are true:
- Type is NOT `feedback` (e.g., `project`, `reference`, `user`)
- Type IS `feedback` but body contains time-sensitive indicators

For each auto-resolvable memory, revalidate it:

Detect platform first for sed syntax:
```bash
if [[ "$(uname)" == "Darwin" ]]; then
  SED_INPLACE="sed -i ''"
else
  SED_INPLACE="sed -i"
fi
```

Then apply:
```bash
$SED_INPLACE 's/^status: questioned$/status: active/' "$file"
$SED_INPLACE '/^questioned-reason:/d' "$file"
$SED_INPLACE "s/^last-validated: .*/last-validated: $(date +%Y-%m-%d)/" "$file"
```

Track auto-resolved files in a list for the report.

After auto-resolution, output:

```
## Auto-Resolved ({count} perpetual feedback memories)

{For each auto-resolved memory, one line:}
- **{name}** ({project}) - {description}
```

## Step 3: Interactive Triage Pass

Group remaining memories by project. For each project group, present memories one at a time.

For each memory, use `AskUserQuestion` with:
- **question**: Format as:
  ```
  [{project}] {name}
  {description}
  Reason: {questioned-reason}
  Preview: {first non-frontmatter, non-blank line of body}
  ```
- **header**: "Triage"
- **multiSelect**: false
- **options**:
  - `Keep` - "Revalidate this memory (set active, update last-validated)"
  - `Delete` - "Remove this memory file permanently"
  - `Show` - "Display full content before deciding"

### Handling "Show"

When user selects "Show":
1. Read and display the full memory body (everything after the frontmatter closing `---`)
2. Re-prompt with only two options:
   - `Keep` - "Revalidate this memory"
   - `Delete` - "Remove this memory file permanently"

### Handling "Keep"

Apply the same sed commands as auto-resolution (Step 2): set status to active, remove questioned-reason, update last-validated.

### Handling "Delete"

```bash
rm "$file"
```

### Early Exit

If the user provides "Other" input containing "done", "stop", or "skip all":
- Stop processing remaining memories
- Record unprocessed memories as "remaining" in the report
- Proceed to Step 4 (sync) and Step 5 (report)

Track kept and deleted files in separate lists.

## Step 4: Auto-Sync

Locate and run the sync script:

```bash
SYNC_SCRIPT="$(find ~/.claude -path '*/memory/*/scripts/sync-memory-to-obsidian.sh' 2>/dev/null | head -1)"
if [[ -z "$SYNC_SCRIPT" ]]; then
  SYNC_SCRIPT="$HOME/.claude/hooks/sync-memory-to-obsidian.sh"
fi
```

If found, run it:
```bash
bash "$SYNC_SCRIPT" 2>/dev/null
```

If not found, warn:
```
Sync script not found. Triage results are saved to source files.
Run /memory:sync manually to update Obsidian.
```

## Step 5: Summary Report

Output a structured report:

```markdown
## Triage Report

**Auto-resolved**: {auto_count} (perpetual feedback)
**Kept**: {kept_count}
**Deleted**: {deleted_count}
**Skipped**: {skipped_count} (files disappeared between scan and action)
**Remaining**: {remaining_count} (early exit)
**Total processed**: {auto_count + kept_count + deleted_count}

{If remaining_count > 0:}
### Remaining (not processed)
{list of remaining memory names and projects}
```

## Rules

- Memory file modifications MUST use `sed` via Bash (files span multiple project directories).
- Memory file deletions MUST use `rm` via Bash.
- Always detect platform (Darwin vs Linux) before using `sed -i`.
- If a file no longer exists when trying to process it (deleted externally), skip it and increment the skipped count.
- The sync step is best-effort. Triage results are applied to source files regardless of sync success.
