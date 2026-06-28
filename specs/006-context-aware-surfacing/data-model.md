# Data Model: Context-Aware Knowledge Surfacing

**Date**: 2026-06-28

## Frontmatter Schema Changes

### Memory Files (`.md` in `~/.claude/projects/<project>/memory/`)

New optional field added to existing frontmatter:

```yaml
---
name: example-memory
description: Example memory description
metadata:
  type: feedback
status: active
last-validated: 2026-06-28
referenced-count: 5          # (from spec 004)
last-referenced: 2026-06-25  # (from spec 004)
contexts:                     # NEW: activity types where referenced
  - debugging
  - reviewing
---
```

**Field: `contexts`**
- Type: YAML list of strings
- Values: From controlled vocabulary (`writing`, `debugging`, `reviewing`, `implementing`, `configuring`, `planning`, `researching`, `refactoring`)
- Max entries: 8 per memory (oldest evicted on overflow)
- Default: absent (backward compatible)
- Updated by: sync hook's context tagging

### Concept Files (`.md` in `~/Obsidian/ro14nd/Claude-Memory/concepts/`)

New optional field added to existing frontmatter:

```yaml
---
name: verify-before-act
description: Always read current state before acting
type: concept
status: active
created: 2026-06-19
last-distilled: 2026-06-22
source-count: 9
membership-count: 10
specializes: []              # (from spec 005)
generalizes:                 # (from spec 005)
  - search-before-create
tensions: []                 # (from spec 005)
contexts:                    # NEW: aggregated from member memories
  - debugging
  - implementing
  - reviewing
---
```

**Field: `contexts`**
- Type: YAML list of strings
- Values: From controlled vocabulary (same as memories)
- Max entries: 5 per concept (for knowledge entry display)
- Default: absent (backward compatible)
- Updated by: distill skill during Phase 2 concept formation/evolution
- Aggregation: frequency-based union of member memory contexts

### Insight Files (`.md` in `~/Obsidian/ro14nd/Claude-Memory/insights/`)

New optional field (same as concepts):

```yaml
---
name: example-insight
description: Cross-project analysis
type: insight
source-projects:
  - project-a
  - project-b
created-date: 2026-06-28
tags:
  - claude-memory
  - insight
contexts:                    # NEW: manually set or derived
  - architecture
  - planning
---
```

**Field: `contexts`**
- Type: YAML list of strings
- Values: From controlled vocabulary
- Default: absent (backward compatible)
- Updated by: manual editing or future automation

## Knowledge Entry Format

### Current Format (unchanged for entries without contexts)

```
- [concept-name](path/to/concept.md) — Description text
```

### New Format (when contexts field is present and non-empty)

```
- [concept-name](path/to/concept.md) — Description text (when: debugging, reviewing)
```

Rules:
- Tags sorted alphabetically
- Maximum 5 tags displayed per entry
- `(when: ...)` suffix appended after the description
- No change to existing entries that lack contexts

## Configuration Schema

New section in `config.yaml`:

```yaml
contexts:
  # Controlled vocabulary of valid activity types
  vocabulary:
    - writing
    - debugging
    - reviewing
    - implementing
    - configuring
    - planning
    - researching
    - refactoring

  # Map skill name patterns to activity types
  # Patterns are matched as prefixes against invoked skill names
  skill_mapping:
    "blog:": writing
    "copyedit:": reviewing
    "prose:": writing
    "code-review": reviewing
    "simplify": refactoring
    "systematic-debugging": debugging
    "speckit-spex": planning
    "speckit-implement": implementing
    "speckit-plan": planning
    "rosa:": configuring
    "deep-research": researching

  # Maximum context tags per memory file
  max_tags_per_memory: 8

  # Maximum context tags displayed per knowledge entry
  max_tags_per_entry: 5
```

Environment variable overrides:
- `CONTEXTS_MAX_TAGS_PER_MEMORY` → `contexts.max_tags_per_memory`
- `CONTEXTS_MAX_TAGS_PER_ENTRY` → `contexts.max_tags_per_entry`
