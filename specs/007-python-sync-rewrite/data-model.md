# Data Model: Python Sync Script Rewrite

## Entities

### Memory File

A markdown file with YAML frontmatter in `~/.claude/projects/<project-id>/memory/`.

**Source path pattern**: `~/.claude/projects/*/memory/*.md` (excludes `MEMORY.md`)

**Frontmatter fields** (input):

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | yes | Kebab-case slug identifier |
| `description` | string | yes | One-line summary |
| `metadata.type` | string | yes | One of: user, feedback, project, reference |
| `status` | string | no | `active` (default) or `questioned` |
| `questioned-reason` | string | no | Reason for questioned status |
| `last-validated` | date | no | YYYY-MM-DD of last validation |
| `referenced-count` | integer | no | Number of session references |
| `last-referenced` | date | no | YYYY-MM-DD of last reference |
| `contexts` | list[string] | no | Activity-type context tags |

**Body**: Markdown text following the closing `---` delimiter.

### Synced File

The transformed copy written to the Obsidian vault.

**Output path pattern**: `<vault>/Claude-Memory/<project-name>/<sanitized-filename>.md`

**Added/transformed frontmatter fields**:

| Field | Type | Source | Description |
|-------|------|--------|-------------|
| `project` | string | Derived from project directory path | Human-readable project name |
| `aliases` | list[string] | Derived from `name` field | Wikilink-friendly aliases |
| `tags` | list[string] | Derived from `metadata.type` + status | Obsidian tags (e.g., `claude-memory`, `type/feedback`) |
| `date-created` | date | File creation time or first sync | ISO date |
| `cssclasses` | list[string] | Fixed | Obsidian CSS classes for styling |

**Body transformation**: Wikilinks injected for matching vault note titles.

### MOC (Map of Contents)

**Path**: `<vault>/Claude-Memory/MOC-Claude-Memory.md`

**Structure**: Auto-generated index with memories grouped by project name, each entry as a wikilink with description.

### MEMORY.md (Per-Project Index)

**Path**: `~/.claude/projects/<project-id>/memory/MEMORY.md`

**Knowledge section**: `## Knowledge` section with entries formatted as:
```
- [concept-name](path) -- description
```

### Concept File

**Path**: `<vault>/Claude-Memory/concepts/<concept-name>.md`

**Relevant fields**:
- `membership` (frontmatter list): Memory names that belong to this concept
- `source-projects` (frontmatter list): Projects contributing to this concept

### Contexts Config

**Path**: `~/.claude/plugins/*/memory/*/config/contexts.yml`

**Structure**: YAML file defining keyword-based rules for activity-type tagging. Rules match against memory content and session transcripts.

## State Files

| File | Purpose | Format |
|------|---------|--------|
| `<vault>/Claude-Memory/.last-sync` | Incremental sync marker | Empty file, mtime is the timestamp |
| `<vault>/Claude-Memory/.sync-lock` | Concurrent execution prevention | Directory (mkdir-based lock) |
| `~/.claude/logs/memory-sync-YYYY-MM-DD.log` | Daily log file | Text, `[timestamp] message` format |

## Transformations

### Frontmatter Transform Pipeline

```
Input memory file
  → parse_memory_file() → (frontmatter_dict, body_str)
  → transform_frontmatter(frontmatter, project_name) → enriched_dict
  → inject_wikilinks(body, vault_titles) → enriched_body
  → write to output path as: ---\n{yaml.dump(enriched_dict)}---\n{enriched_body}
```

### Project Name Extraction

```
Input: "-Users-rhuss-Work-projects-openshell-OpenShell"
  → Strip leading dash
  → Remove user home prefix (Users-rhuss-)
  → Split on dashes
  → Skip common segments (Work, Development, projects, context, engineering, etc.)
  → Return remaining segments joined by dash
Output: "openshell-OpenShell"
```

### Staleness Detection

```
For each memory file:
  age = today - last-validated
  if age > AGE_THRESHOLD_DAYS (default: 90):
    flag as questioned (reason: "age")

For each project:
  latest_session = max(mtime of *.jsonl in project dir)
  if today - latest_session > INACTIVITY_THRESHOLD_DAYS (default: 30):
    flag all project memories as questioned (reason: "project-inactive")
```

### Activation Tracking

```
For each project with sessions newer than .last-sync:
  For each memory in that project (excluding questioned):
    referenced-count += 1
    last-referenced = today
```
