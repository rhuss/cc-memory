# Data Model: Memory Triage Command

## Entities

### Questioned Memory

A memory file with `status: questioned` in its YAML frontmatter.

| Field | Location | Required | Description |
|-------|----------|----------|-------------|
| `name` | top-level | yes | Kebab-case identifier |
| `description` | top-level | yes | One-line summary |
| `type` | top-level or `metadata.type` | yes | Memory type: `feedback`, `user`, `project`, `reference` |
| `status` | top-level | yes | Must be `questioned` to appear in triage |
| `questioned-reason` | top-level | yes | Why flagged: `age`, `contradiction`, `orphan` |
| `last-validated` | top-level or `metadata.last-validated` | no | Date of last validation (YYYY-MM-DD) |

**Resolution order for `type`**: Check top-level `type:` first, fall back to `metadata.type:`.

### Triage Session State

In-memory state tracked during the triage run. Not persisted to disk.

| Field | Type | Description |
|-------|------|-------------|
| `auto_resolved` | list of paths | Files auto-revalidated in Pass 1 |
| `kept` | list of paths | Files manually kept in Pass 2 |
| `deleted` | list of paths | Files manually deleted in Pass 2 |
| `skipped` | list of paths | Files that disappeared between scan and triage |
| `remaining` | list of paths | Files not yet processed (for early exit) |

## State Transitions

```
questioned --[auto-resolve (perpetual feedback)]--> active (last-validated updated)
questioned --[user keeps]--> active (last-validated updated)
questioned --[user deletes]--> (file removed)
questioned --[user exits early]--> questioned (unchanged, stays in queue)
```

## Classification Logic

```
Is type == "feedback"?
├── No  → interactive triage
└── Yes → Does body contain time-sensitive indicators?
    ├── Yes → interactive triage
    └── No  → auto-resolve
```

### Time-Sensitive Indicators

Substring patterns checked against the memory body (case-insensitive):
- Version patterns: `v1`, `v2`, `v3`, `1.x`, `2.x`, `3.x`, `.0.`
- Year patterns: `2024`, `2025`, `2026`, `2027`
- Temporal phrases: `current sprint`, `after the migration`, `before the release`, `this quarter`, `next month`, `temporary`, `until we`, `for now`
