# Data Model: Memory Activation & Provenance

## Entity: Memory File (updated)

Memory files are markdown with YAML frontmatter in `~/.claude/projects/<project>/memory/`.

### Existing Fields (unchanged)

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | yes | Kebab-case slug identifier |
| `description` | string | yes | One-line summary |
| `type` | string | yes | One of: user, feedback, project, reference |
| `status` | string | no | `active` (default) or `questioned` |
| `last-validated` | date (YYYY-MM-DD) | no | When the memory was last confirmed accurate |
| `questioned-reason` | string | no | Why the memory was flagged (age, contradiction, orphan, inactive) |
| `metadata.originSessionId` | string | no | CC-generated session ID that created this memory |

### New Fields (added by this feature)

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `referenced-count` | integer | no | 0 (implicit) | Cumulative count of sessions where this memory was in working context |
| `last-referenced` | date (YYYY-MM-DD) | no | (absent) | Date of the most recent session where this memory was in working context |

### Field Behavior

- **Backward compatibility**: All existing commands treat absent activation fields as "no data" and fall back to previous behavior.
- **Monotonic increment**: `referenced-count` only increases. It is never decremented or reset.
- **Date update**: `last-referenced` is overwritten (not appended) on each reference event.
- **Write timing**: Fields are updated by the sync hook during SessionEnd, not during the session itself.

### Example: Memory Before Activation Tracking

```yaml
---
name: verify-before-act-pattern
description: "Always read current state before taking action"
type: feedback
status: active
last-validated: 2026-06-20
metadata:
  originSessionId: abc123-def456
---
Body content here.
```

### Example: Same Memory After Several Sessions

```yaml
---
name: verify-before-act-pattern
description: "Always read current state before taking action"
type: feedback
status: active
last-validated: 2026-06-20
referenced-count: 7
last-referenced: 2026-06-25
metadata:
  originSessionId: abc123-def456
---
Body content here.
```

## Entity: Staleness Decision (computed, not stored)

The staleness detector computes a decision for each memory using this logic:

| Condition | Threshold | Action |
|-----------|-----------|--------|
| `last-referenced` within 30 days | `active_protection_days` | SKIP (never flag) |
| `referenced-count` is 0 or absent AND age > 60 days | `inactive_no_refs_threshold_days` | Flag as `questioned` (reason: `inactive`) |
| `referenced-count` > 0 AND `last-referenced` older than 30 days AND age > 90 days | `validation_threshold_days` | Flag as `questioned` (reason: `age`) |
| No activation fields AND age > 90 days | `validation_threshold_days` | Flag as `questioned` (reason: `age`) (legacy fallback) |

"Age" is computed as days since `last-validated` (or days since file creation if `last-validated` is absent).

## Entity: Config (updated)

`memory/knowledge/config.yaml` gains new entries under `staleness:`:

```yaml
staleness:
  validation_threshold_days: 90           # existing: age-only threshold
  project_inactivity_days: 60             # existing: project git inactivity
  inactive_no_refs_threshold_days: 60     # new: tighter threshold for zero-ref memories
  active_protection_days: 30              # new: recent-reference protection window
```

All values overridable via environment variables:
- `STALENESS_INACTIVE_NO_REFS_DAYS` overrides `inactive_no_refs_threshold_days`
- `STALENESS_ACTIVE_PROTECTION_DAYS` overrides `active_protection_days`
