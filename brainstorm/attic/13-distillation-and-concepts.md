# Brainstorm: Distillation and Hofstadter-Inspired Concepts

**Date:** 2026-06-17
**Status:** spec-created (spec 001-memory-distill-concepts)

## Problem Framing

The cc-memory plugin (brainstorm #12) consolidates Claude Code's memory management into a single plugin with sync, lint, insights, and lifecycle governance. But it remains a flat system: memories accumulate across projects without any mechanism to derive higher-level knowledge from them.

The Red Hat Emerging Technologies blog post ["From Context to Dreams: Architecting Memory for AI Agents"](https://next.redhat.com/2026/06/01/from-context-to-dreams-architecting-memory-for-ai-agents/) frames agent memory as a layered architecture with background maintenance and "dreaming" (consolidation, deduplication, stale eviction, forming new associations, deriving new knowledge). The post's key equation:

> Agent capability = model + harness + memory + environment + evolution

cc-memory currently handles *memory* but not *evolution*. Memories are written and synced but never analyzed as a corpus. Cross-project patterns exist but are only captured when a human notices them and manually triggers `/memory:insight`.

Hofstadter and Sander's "Surfaces and Essences: Analogy as the Fuel and Fire of Thinking" provides the cognitive framework for how higher-level knowledge should form. Their core insights, applied to agent memory:

1. **Concepts form through analogy**: When structurally similar patterns recur across different contexts (projects, domains), they constitute a concept. A concept is not a tag or category but an abstraction distilled from concrete instances.
2. **Concepts relate to each other**: Concept-to-concept relationships are not fixed. Their relevance depends on the context in which they're recalled. A concept about "config drift detection" relates strongly to "staleness governance" when thinking about memory lifecycle, but weakly when thinking about Kubernetes operations.
3. **Membership is fuzzy, not binary**: A memory doesn't "belong" or "not belong" to a concept. It has a distance from the concept's center. Core members exemplify the pattern directly; peripheral members share surface-level similarities but diverge in essence.

## Approaches Considered

### A: Skill-Driven Distillation (chosen)

Distillation is a Claude skill (`/memory:distill`) that runs entirely within a CC session. Claude reads the full memory corpus, performs consolidation and then concept formation, and writes the results as markdown files.

**How it works:**
- **Consolidation phase**: Claude reads all project memories, identifies duplicates, contradictions, and verbose entries. Writes fixes directly to the source memory files.
- **Distillation phase**: Claude analyzes the consolidated corpus for cross-project structural patterns (Hofstadter-style analogies). Produces concept files in `Claude-Memory/concepts/`.
- **Concept format**: Markdown with frontmatter (name, description, source-memories, related-concepts with context tags, membership list with qualitative distance: core/related/peripheral).
- **Trigger**: Manual via `/memory:distill`, with a suggestion line in `~/.claude/MEMORY.md` when the corpus grows past a threshold.
- **Relationships**: Concept-to-concept links as wikilinks with context annotations. Updated each distillation run.

- Pros: No new infrastructure. Uses Claude's own analogical reasoning for the hard part. Concepts are human-readable markdown. Works today.
- Cons: Quality depends on Claude's analysis within a single context window. Very large corpora might not fit. No embedding-based similarity, relationships are text-approximated.

### B: Skill + Background Script Pipeline

Split distillation into two stages. Consolidation runs as a bash script in the SessionEnd hook (mechanical, rule-based). Distillation runs as a Claude skill (requires reasoning).

- Pros: Consolidation runs automatically, reducing manual overhead. Claude's context window is spent on the creative work (distillation) rather than mechanical cleanup.
- Cons: Two systems to maintain (bash + skill). Bash-based similarity detection is crude compared to what Claude can do.

### C: MCP Server for Memory Operations

Add a lightweight MCP server that indexes the memory corpus and provides tools for similarity search, duplicate detection, and concept management. The skill calls MCP tools instead of reading files directly.

- Pros: Scales to large corpora. Similarity search is real, not text-approximated. Foundation for the future embedding layer.
- Cons: Significant engineering effort. Running service dependency. Overkill for the current corpus size.

**Deferred to brainstorm #14** (semantic memory layer).

## Decision

**Approach A: Skill-Driven Distillation.** The corpus is small enough that Claude can hold it in context. The value is in concept formation, which requires Claude's reasoning. No new infrastructure, and the concept file format designed now carries forward unchanged when embeddings are added later.

## Key Requirements

### `/memory:distill` command

- Two-phase, single command: consolidation then distillation
- **Consolidation**: Dedup, merge redundant memories, compress verbose ones, fix contradictions. Writes changes to source memory files.
- **Distillation**: Analyze consolidated corpus for structural patterns across projects. Form concepts via analogical reasoning.
- `/memory:lint` remains read-only diagnostic. Distill is the active counterpart.

### Concept artifacts

- Stored in `~/Obsidian/ro14nd/Claude-Memory/concepts/`
- Distinct from insights (human-triggered, point-in-time) and project memories (raw observations)
- File structure:

```
~/Obsidian/ro14nd/Claude-Memory/
├── insights/          # human-triggered, point-in-time
├── concepts/          # machine-derived, evolving
├── <project-dirs>/    # synced project memories
└── MOC-Claude-Memory.md
```

### Concept file format

Each concept file captures:
- **The analogical pattern**: What structural similarity was found across memories
- **Source memories**: Which memories contributed to forming this concept (with project attribution)
- **Related concepts**: Wikilinks to other concepts, annotated with the contexts in which the relationship is strong
- **Membership**: Ranked list of source memories with qualitative distance (core, related, peripheral)
- **Evolution**: How the concept changed across distillation runs (strengthened, weakened, merged)

### Concept relationships

- Context-dependent: A relationship between two concepts has different relevance depending on the current working context
- Represented as wikilinks with context annotations in the file-based approximation
- Designed to be replaceable by embedding-based similarity in the future (brainstorm #14)

### Fuzzy membership

- A memory's relationship to a concept is not binary
- File-based approximation: ranked list with qualitative labels (core/related/peripheral)
- Designed to be replaceable by embedding distance in the future (brainstorm #14)

### Trigger mechanism

- **Manual**: Run `/memory:distill` anytime
- **Automatic suggestion**: The SessionEnd sync hook tracks memory corpus growth since last distillation (via `.last-distill` timestamp). When new/modified memories exceed a threshold (~15-20), append a suggestion line to `~/.claude/MEMORY.md`. Claude sees this at next session start (any project) and suggests running distillation. Line is removed after distillation completes.

### MOC integration

- `MOC-Claude-Memory.md` gains a "Concepts" section alongside existing project and insight sections
- Concepts listed with their source project count and membership size

## Open Questions

- What should the concept file frontmatter schema look like exactly? (fields, types, required vs optional)
- How should concept evolution be tracked across distillation runs? Append-only log in the file, or separate changelog?
- What's the right threshold for the automatic suggestion? Needs tuning based on real usage.
- How should distillation handle a corpus too large for Claude's context window? Chunked passes? Project-by-project then cross-project?
- How should concepts interact with the existing entity resolution flow? Should concept formation inform the "search before creating" behavior?
- Should concepts be synced back into CC's memory system (as a special memory type), or do they only live in the Obsidian layer?

## References

- Brainstorm #12: [cc-memory plugin](12-cc-memory-plugin.md) (packaging and migration, completed)
- Brainstorm #14: Semantic memory layer (embeddings, vector search, MCP server) (future)
- Blog post: [From Context to Dreams: Architecting Memory for AI Agents](https://next.redhat.com/2026/06/01/from-context-to-dreams-architecting-memory-for-ai-agents/)
- Book: "Surfaces and Essences: Analogy as the Fuel and Fire of Thinking" by Douglas Hofstadter and Emmanuel Sander
