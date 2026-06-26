# Implementation Plan: Concept Relationships and Evolution

**Branch**: `005-concept-relationships` | **Date**: 2026-06-26 | **Spec**: [spec.md](spec.md)

## Summary

Add formal relationship tracking to cc-memory's concept system: hierarchy links (specializes/generalizes), tension edges (concepts that conflict in context), evolution tracking per distillation run, and contradiction-as-creative-signal for new concept formation. All changes are in the distill skill (SKILL.md) and concept file format, with minor sync script updates.

## Technical Context

**Language/Version**: Bash (sync script), Markdown (SKILL.md skill instructions, concept files)
**Primary Dependencies**: None new (existing awk, sed, date)
**Storage**: Markdown files with YAML frontmatter (concept files in Obsidian vault)
**Target Platform**: macOS and Linux
**Project Type**: Claude Code plugin (skills + shell scripts)
**Constraints**: No breaking changes to existing concept format; new fields optional

## Constitution Check

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Spec-First | PASS | Spec written and clarified |
| II. Lifecycle Governance | PASS | Evolution tracking strengthens lifecycle awareness |
| III. Safe Operations | PASS | Relationships proposed interactively; no auto-modification without user input |
| IV. Documentation Currency | PASS | README will be updated |

## Project Structure

### Source Code (modified files)

```text
memory/
├── skills/
│   └── distill/
│       └── SKILL.md          # Main changes: relationship detection, evolution tracking, contradiction-as-signal
└── scripts/
    └── sync-memory-to-obsidian.sh  # Minor: parse new frontmatter fields, hierarchy-aware surfacing
```

### Concept file format (updated)

```yaml
---
name: search-before-create
description: "..."
type: concept
status: active
created: 2026-06-19
last-distilled: 2026-06-26
source-count: 4
membership-count: 4
specializes:
  - verify-before-act
generalizes: []
tensions:
  - concept: pipeline-discipline
    boundary: "when entity creation is part of an automated pipeline"
---
```

## Implementation Approach

### Component 1: Distill Skill - Relationship Detection (Phase 2)

Add Step 2.2 "Relationship Detection" after existing pattern detection. This step:

1. After concepts are formed/updated, reads all concept files
2. Compares each pair for hierarchy signals:
   - Explicit prose in Related Concepts ("a specialization of X")
   - Pattern subsumption (one pattern is a narrower application of another)
   - Membership overlap (one concept's core members are a subset)
3. Proposes each detected relationship to the user interactively
4. On acceptance, updates both concept files' frontmatter (bidirectional)

### Component 2: Distill Skill - Tension Detection (Phase 2)

Add Step 2.3 "Tension Detection" after hierarchy detection:

1. Identifies concept pairs sharing 2+ members
2. Evaluates whether their patterns can conflict in the same context
3. Proposes each tension with a boundary description
4. On acceptance, adds `tensions` entries to both concept files

### Component 3: Distill Skill - Evolution Tracking (Phase 2/3)

Modify concept file writing to track changes per run:

1. Before updating a concept, read its current membership count and relationships
2. After updating, compare old vs new state
3. Append a timestamped entry to the Evolution section
4. For stable concepts, record "Stable (no changes)"

### Component 4: Distill Skill - Contradiction as Creative Signal (Phase 1)

Modify contradiction resolution in Phase 1, Step 1.5:

1. When a contradiction is detected between two memories
2. Before standard resolution options (scope, retire, merge)
3. Offer: "Could a higher-level concept reconcile both?"
4. On acceptance, create a new concept with both memories as core members
5. On rejection, proceed with standard resolution

### Component 5: Sync Script - Parse New Frontmatter Fields

Update `transform_frontmatter()` to read and pass through `specializes`, `generalizes`, and `tensions` fields during Obsidian sync.

### Component 6: Sync Script - Hierarchy-Aware Knowledge Surfacing

Update `refresh_all_knowledge_indexes()`: if concept A is relevant to a project and A generalizes concept B, then B is also relevant to that project.
