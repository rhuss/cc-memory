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
find ~/.claude/projects -path '*/memory/*.md' ! -name 'MEMORY.md' -exec grep -l '^\s*status:\s*questioned' {} \; 2>/dev/null
```

For each file found, extract frontmatter fields using grep/sed:
- `name`: `grep '^\s*name:' "$file" | head -1 | sed 's/.*name:\s*//'`
- `description`: `grep '^\s*description:' "$file" | head -1 | sed 's/.*description:\s*//' | sed 's/^"//' | sed 's/"$//'`
- `type`: Extract with `grep -E '^\s*type:' "$file" | head -1 | sed 's/.*type:\s*//'` (matches both top-level and indented type fields; first match wins, which is top-level if present)
- `questioned-reason`: `grep '^\s*questioned-reason:' "$file" | head -1 | sed 's/.*questioned-reason:\s*//'`
- `project`: Extract from directory path: `basename "$(dirname "$(dirname "$file")")"`
- `preview`: First non-blank body line: `awk '/^---$/{ if(++c==2) flag=1; next } flag && NF{ print; exit }' "$file"`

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
2. Questioned-reason is `age` (NOT `contradiction` or `orphan`, which require human judgment)
3. Body content does NOT contain any time-sensitive indicators (case-insensitive substring match):
   - Version patterns: `v1`, `v2`, `v3`, `v4`, `v5`, `1.x`, `2.x`, `3.x`, `.0.`
   - Year patterns: `2024`, `2025`, `2026`, `2027`
   - Temporal phrases: `current sprint`, `after the migration`, `before the release`, `this quarter`, `next month`, `temporary`, `until we`, `for now`

**Needs review** if any of these are true:
- Type is NOT `feedback` (e.g., `project`, `reference`, `user`)
- Type IS `feedback` but body contains time-sensitive indicators

For each auto-resolvable memory, revalidate it:

Define a revalidation function that handles platform-specific sed and error checking:

```bash
sedi() {
  if [[ "$(uname)" == "Darwin" ]]; then
    sed -i '' "$@"
  else
    sed -i "$@"
  fi
}
```

Then apply revalidation. Check file exists before modifying, and verify sed succeeds.

**Important**: `last-validated` MUST be at the top level in frontmatter (not indented under `metadata:`). The staleness detection reads both locations, but writing at top-level ensures consistent behavior.

```bash
if [[ -f "$file" ]]; then
  if sedi 's/^status: questioned$/status: active/' "$file" && \
     sedi '/^questioned-reason:/d' "$file"; then
    # Update or add top-level last-validated
    if grep -q '^last-validated:' "$file"; then
      sedi "s/^last-validated: .*/last-validated: $(date +%Y-%m-%d)/" "$file"
    else
      sedi "/^status: active$/a\\
last-validated: $(date +%Y-%m-%d)" "$file"
    fi
    # Track as auto-resolved
  else
    # sed failed, track as skipped
  fi
else
  # File disappeared, track as skipped
fi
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
  - `Skip remaining` - "Stop triage here, leave remaining memories as-is"

### Handling "Show"

When user selects "Show":
1. Read and display the full memory body (everything after the frontmatter closing `---`)
2. Re-prompt with only two options:
   - `Keep` - "Revalidate this memory"
   - `Delete` - "Remove this memory file permanently"

### Handling "Keep"

Apply the same `sedi` function from Step 2: set status to active, remove questioned-reason, update last-validated. Check file exists before modifying.

### Handling "Delete"

```bash
rm "$file"
```

### Handling "Skip remaining"

When user selects "Skip remaining":
- Stop processing remaining memories immediately
- Record unprocessed memories as "remaining" in the report
- Proceed to Step 4 (sync) and Step 5 (report)

Track kept and deleted files in separate lists.

## Step 4: Auto-Sync

Run this plugin's sync script:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/sync-memory-to-obsidian.py" 2>/dev/null
```

If `${CLAUDE_PLUGIN_ROOT}` was not replaced with a path when this skill loaded, use this skill's base directory instead: the script is `<base directory>/../../scripts/sync-memory-to-obsidian.py`. Never locate it with `find ~/.claude`: the plugin cache keeps copies of older plugin versions, and an old script writes vault folders under outdated project names.

If the script exists at neither path, warn:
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
