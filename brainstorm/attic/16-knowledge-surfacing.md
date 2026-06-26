# Brainstorm: Knowledge Surfacing in Sessions

**Date:** 2026-06-20
**Status:** spec-created (spec 002-knowledge-surfacing)

## Problem Framing

Distillation produces concepts (and in future, beliefs) that live in the
Obsidian vault (`~/Obsidian/ro14nd/Claude-Memory/concepts/`). Insights
already live in `insights/`. None of these are auto-loaded into CC sessions.
Claude only sees per-project memories from `~/.claude/projects/<project>/memory/`
and the global `~/.claude/CLAUDE.md`.

The corpus is expected to grow considerably over time. Putting everything into
CLAUDE.md won't scale. The system needs a mechanism that surfaces relevant
knowledge in sessions automatically, without bloating the context window.

## Approaches Considered

### A: On-Demand Recall (Claude checks concepts when it recognizes a pattern)
- Pros: Zero context cost until needed, conceptually clean
- Cons: Unreliable. Claude needs something in context to know concepts exist.
  Without a trigger, it won't spontaneously look. Same problem insights have today.

### B: Session-Start Briefing (load all relevant concepts at session start)
- Pros: Guaranteed visibility, project-specific filtering
- Cons: Doesn't scale. 50 concepts across 15 projects means loading too much
  at session start. Front-loads context cost whether or not it's needed.

### C: Unified Knowledge Index in MEMORY.md (chosen)
- Pros: Uses existing auto-load mechanism (MEMORY.md is always read), minimal
  context cost (one line per knowledge entry), project-specific (only entries
  relevant to this project), type-agnostic (concepts, insights, and future
  beliefs all surface the same way). Claude reads the full file on demand when
  it recognizes a matching situation.
- Cons: Knowledge isn't surfaced until someone writes the entries. Needs a
  write mechanism.

### D: MCP/Tool-Based Retrieval
- Pros: Most technically robust, clean context window
- Cons: Heaviest infrastructure. Essentially brainstorm #14. Premature before
  understanding usage patterns.

## Decision

**Approach C: Unified `## Knowledge` section in each project's MEMORY.md.**

### Knowledge Maturity Pipeline

Insights, concepts, and beliefs are three maturity stages of the same thing,
not three separate systems:

```
insight (raw observation) → concept (recurring pattern) → belief (weighted conviction)
```

All three surface through the same mechanism: a `## Knowledge` section in
MEMORY.md with one-line entries pointing to files. The type lives in the file's
frontmatter (`type: insight|concept|belief`), not in the index.

Example MEMORY.md section:
```markdown
## Knowledge
- [verify-before-act](~/Obsidian/.../concepts/verify-before-act.md) — always read current state before acting
- [search-before-create](~/Obsidian/.../concepts/search-before-create.md) — search for existing entities before creating
- [testing-patterns](~/Obsidian/.../insights/insight-testing-patterns.md) — cross-project testing comparison (Go vs Python)
```

### Two-Tier Execution Model

Split distillation into autonomous and interactive phases:

**Autonomous (SessionEnd hook):**
- Dedup obvious duplicates (identical name+description across projects)
- Compress verbose entries (body restates description)
- Refresh the `## Knowledge` section in each project's MEMORY.md
- Update concept membership counts
- Flag snapshot memories (brainstorm #15)

These are mechanical operations that don't need user input. They run as part
of the existing sync hook at session end.

**Interactive (`/memory:distill`):**
- Contradiction resolution (requires user choice)
- New concept formation (requires pattern validation)
- Concept merge suggestions (requires approval)
- Snapshot memory triage (requires keep/extract/retire decision)
- Belief confidence adjustments (future, requires judgment)

The suggestion mechanism nudges the user when interactive work has accumulated
(20+ new memories, or new contradictions detected, or concepts below threshold).

### Project Relevance Matching

A knowledge entry appears in a project's MEMORY.md only if:
- **Concepts**: The project has memories in the concept's membership list
- **Insights**: The project appears in the insight's `source-projects` frontmatter
- **Beliefs** (future): The project has memories that contributed to the belief

This keeps each project's knowledge section small and relevant.

## Key Requirements

1. Single `## Knowledge` section in MEMORY.md (not separate sections per type)
2. One line per entry: wikilink + one-line description
3. Type distinguished by frontmatter in the knowledge file, not the index
4. Autonomous consolidation at SessionEnd (dedup, compress, refresh index)
5. Interactive distillation stays manual with suggestion nudge
6. Project-relevance filtering for knowledge entries
7. The system evolves automatically over time as sessions accumulate

## Open Questions

- Should the autonomous phase run every session, or only when changes are
  detected? (Every session is simpler but adds ~1-2s to session end.)
- How much dedup can be done autonomously without false positives? The current
  distill skill asks for no approval on dedup, so the same threshold could
  apply to the autonomous phase.
- Should the Knowledge section replace the existing memory index entries in
  MEMORY.md, or coexist alongside them?
- When beliefs are introduced, what's the minimum confidence threshold for
  surfacing in the Knowledge section?

## References

- Brainstorm #13: [Distillation and concepts](13-distillation-and-concepts.md)
- Brainstorm #14: [Semantic memory layer](14-semantic-memory-layer.md) (parked, future infrastructure)
- Brainstorm #15: [Snapshot memory detection](15-snapshot-memory-detection.md)
- Blog post: [From Context to Dreams](https://next.redhat.com/2026/06/01/from-context-to-dreams-architecting-memory-for-ai-agents/)
- Open thread from #13: "Whether concepts should sync back into CC's memory system"
