# Data Model: Knowledge Surfacing in Sessions

**Date**: 2026-06-20

## Entities

### Knowledge Entry (in MEMORY.md)

A single line in the `## Knowledge` section. Not a standalone file.

**Format**: `- [name](absolute-path) — one-line description`

**Fields** (extracted from the line):
- `name`: The knowledge file's `name` frontmatter field (kebab-case slug)
- `path`: Absolute path to the knowledge file in the Obsidian vault
- `description`: The knowledge file's `description` frontmatter field

**Example**:
```
- [verify-before-act](/Users/rhuss/Obsidian/ro14nd/Claude-Memory/concepts/verify-before-act.md) — always read current state before acting
```

### Knowledge File (Concept)

Existing entity from spec 001. Located in `{output_base}/{concepts_dir}/`.

**Relevant frontmatter fields for knowledge surfacing**:
- `name`: Slug used as entry name
- `description`: One-line description used in entry
- `type`: Must be `concept`
- `status`: Must be `active` to be included (skip `questioned`, `retired`, `merged`)

**Membership section** (parsed for project matching):
```markdown
## Membership

### Core
- `cc-deck/feedback_deep_review.md` — description

### Related
- `cc-spex/feedback_preserve_hooks.md` — description

### Peripheral
- `cc-blog/feedback_external_links.md` — description
```

Project name is the segment before `/` in each membership entry.

### Knowledge File (Insight)

Existing entity. Located in `{output_base}/insights/`.

**Relevant frontmatter fields for knowledge surfacing**:
- `name`: Slug used as entry name
- `description`: One-line description used in entry
- `type`: Must be `insight`
- `source-projects`: YAML list of contributing project short names

**Example frontmatter**:
```yaml
source-projects:
  - cc-blog
  - cc-spex
```

### Knowledge File (Belief) — Future

Not implemented in this spec. Expected format:
- `type: belief`
- `confidence`: Float 0.0-1.0
- `contributing-projects`: YAML list (analogous to source-projects)

The knowledge index writer should be structured to accommodate this type when it arrives (same parsing pattern: type check + project list extraction).

## Relationships

```
Knowledge File (concept/insight) 1 ──── * Knowledge Entry (in MEMORY.md)
     │
     │ membership / source-projects
     │
     ▼
CC Project Directory  1 ──── 1 MEMORY.md
```

A single knowledge file can produce entries in multiple projects' MEMORY.md files (one per participating project). A project's MEMORY.md can have entries from multiple knowledge files.

## Project Name Mapping

| CC Directory Name | extract_project_name() Output | Matches Membership |
|---|---|---|
| `-Users-rhuss-Development-ai-cc-deck-cc-deck` | `cc-deck` | `cc-deck/...` |
| `-Users-rhuss-Development-context-engineering-cc-spex` | `cc-spex` | `cc-spex/...` |
| `-Users-rhuss-Blog` | `Blog` | `Blog/...` |
| `-Users-rhuss-Work` | `Work` | `Work/...` |

The mapping relies on `extract_project_name()` in the sync script, which strips known path prefixes and returns the last meaningful path segment(s).
