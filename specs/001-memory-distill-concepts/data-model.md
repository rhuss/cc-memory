# Data Model: Memory Distillation and Concept Formation

## Entities

### Memory (existing)

A CC memory file stored in `~/.claude/projects/<project-dir>/memory/<name>.md`.

| Field | Location | Required | Description |
|-------|----------|----------|-------------|
| name | frontmatter | yes | kebab-case identifier |
| description | frontmatter | yes | one-line summary |
| type | frontmatter (metadata) | yes | user, feedback, project, reference |
| status | frontmatter | no | active (default), questioned, retired, revised |
| last-validated | frontmatter | no | YYYY-MM-DD, used for staleness detection |
| superseded-by | frontmatter | no | name of replacement memory (when status=revised) |
| questioned-reason | frontmatter | no | why the memory was questioned (age, project-inactive, contradiction) |
| body | content | yes | memory content with optional `[[wikilinks]]` |

### Concept (new)

A derived abstraction stored in `<output-dir>/concepts/<name>.md`.

| Field | Location | Required | Description |
|-------|----------|----------|-------------|
| name | frontmatter | yes | kebab-case identifier |
| description | frontmatter | yes | one-line summary of the analogical pattern |
| type | frontmatter | yes | always `concept` |
| status | frontmatter | yes | active, questioned, retired, merged |
| created | frontmatter | yes | YYYY-MM-DD of first distillation |
| last-distilled | frontmatter | yes | YYYY-MM-DD of most recent distillation |
| source-count | frontmatter | yes | number of source memories |
| membership-count | frontmatter | yes | total members (core + related + peripheral) |
| superseded-by | frontmatter | no | name of target concept (when status=merged) |
| Pattern | body section | yes | prose description of the structural analogy |
| Membership | body section | yes | ranked list with distance labels |
| Related Concepts | body section | no | wikilinks with context annotations |
| Evolution | body section | yes | append-only log of changes |

### Membership (implicit, within concept)

The relationship between a memory and a concept. Not a separate file.

| Field | Location | Description |
|-------|----------|-------------|
| memory-ref | body list item | `project/filename` reference to the source memory |
| distance | body list item | core, related, or peripheral |
| project | body list item | project name the memory belongs to |

### Relationship (implicit, within concept)

A connection between two concepts. Not a separate file.

| Field | Location | Description |
|-------|----------|-------------|
| target | body list item | `[[concept-name]]` wikilink |
| contexts | body list item | comma-separated contexts where relationship is strong |

## State Transitions

### Memory Status (existing, unchanged)

```
active → questioned (by staleness/distillation)
questioned → active (revalidated)
questioned → revised (superseded)
questioned → retired (no longer relevant)
retired → active (reactivated)
revised → (terminal, follow superseded-by)
```

### Concept Status (new)

```
active → questioned (falls below viability threshold)
questioned → active (gains new supporting memories)
questioned → retired (still below threshold after next distillation)
questioned → merged (combined into another concept)
active → merged (combined into another concept)
merged → (terminal, follow superseded-by)
retired → active (reactivated by new evidence)
```

## Files Modified by Distillation

| File | Phase | Action |
|------|-------|--------|
| `~/.claude/projects/*/memory/*.md` | Consolidation | Merge, compress, update status/frontmatter |
| `<output-dir>/concepts/*.md` | Distillation | Create new / update existing concepts |
| `<output-dir>/MOC-Claude-Memory.md` | Report | Add/update Concepts section |
| `~/.claude/MEMORY.md` | Report | Remove distillation suggestion line |
| `<output-dir>/.last-distill` | Report | Update timestamp |

## Files Modified by Sync Hook (suggestion tracking)

| File | When | Action |
|------|------|--------|
| `<output-dir>/.last-distill` | Read at sync time | Compare against memory file timestamps |
| `~/.claude/MEMORY.md` | When threshold exceeded | Append/update suggestion line |
