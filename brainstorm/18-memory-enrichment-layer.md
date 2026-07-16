# Brainstorm: Memory Enrichment Layer

**Date:** 2026-06-26
**Status:** spec-created (specs 004, 005, 006)

## Problem Framing

cc-memory's core pipeline is working: memories accumulate, distill forms concepts, knowledge surfaces in MEMORY.md, triage keeps the corpus healthy. Five concepts exist across 7 projects. The foundation is solid.

The landscape research (research/memory-systems.md) surveyed MemOS, EverMemOS, MemoryOS, semantic-memory, Mem0, Letta, and Zep/Graphiti alongside Hofstadter's "Surfaces and Essences." The key finding: most systems optimize for retrieval (find similar things), but cc-memory's ambition is deeper, detecting structural patterns across different domains. The LLM already serves as the analogy engine. What's missing is a richer substrate for the LLM to reason over.

Three gaps in the current substrate:

1. **No activation dynamics.** All memories are equally available. There's no signal for which memories are actively useful vs. quietly decaying. The staleness detector uses age only. A memory referenced in every session should be treated very differently from one never referenced since creation.

2. **Flat concept structure.** Concepts have members (core/related/peripheral) but no relationships to each other. "search-before-create" is a specialization of "verify-before-act" but this is only documented as prose in the concept body. There's no inheritance, no tension edges, no hierarchy.

3. **Static knowledge surfacing.** The Knowledge section in MEMORY.md lists all concepts relevant to a project. It doesn't consider what the user is currently doing. When writing a blog post, "authentic-voice" matters but "pipeline-discipline" doesn't. When debugging, the reverse.

## Approaches Considered

### A: Three Independent Enrichment Specs (chosen)

Produce three small, independent specs that each enrich one dimension of the substrate:

**Spec: Activation & Provenance**
- Add frontmatter fields: `referenced-count`, `last-referenced`, `created-in-session`
- The sync hook tracks which memories were referenced during a session (via transcript analysis or MEMORY.md access patterns)
- Staleness detector uses activation score (recency + frequency) alongside age
- Distill uses activation data to prioritize concept candidates: memories referenced across 3+ projects are auto-promoted
- Informed by: semantic-memory's ACT-R activation model, MemOS MemCube provenance chains, MemoryOS tiered promotion

**Spec: Concept Relationships**
- Formalize concept hierarchies: `specializes` and `generalizes` links in concept frontmatter
- Add tension edges: pairs of concepts that apply in the same context but pull in different directions (e.g., "pipeline-discipline" vs "respect-user-state" when a destructive action is part of a pipeline)
- Track concept evolution: membership count and strength change across distillation runs
- Use contradiction as creative signal: when two memories contradict, ask whether a higher-level concept reconciles both
- Informed by: Zep/Graphiti temporal edges, Mem0 graph memory, Hofstadter's inter-category sliding

**Spec: Context-Aware Surfacing**
- Instead of listing all project-relevant knowledge statically, use the current task context to rank which entries matter most
- The LLM reads the Knowledge section and the current task, then mentally filters; this spec makes that filtering explicit by adding context hints to knowledge entries
- Add `contexts` field to concept frontmatter (e.g., "writing", "debugging", "reviewing") derived from the situations where the concept has been referenced
- Knowledge entries include a brief context hint so Claude can skip irrelevant ones without reading the full concept file
- Informed by: MemOS scheduling, EverMemOS foresight signals, Letta agent-managed paging

### B: Single Unified Enrichment Spec

One larger spec covering all three dimensions. Risk of scope creep; harder to implement incrementally.

### C: Research-First, Spec Later

Run deeper research into each landscape system before speccing. Read the MemOS, EverMemOS, and semantic-memory papers in detail. Risk of analysis paralysis; the current research doc already extracted the key ideas.

## Decision

**Approach A: Three independent specs.** Each can be implemented and evaluated independently. Order of priority:

1. **Activation & Provenance** (highest value, enables the other two)
2. **Concept Relationships** (deepens what distill produces)
3. **Context-Aware Surfacing** (improves knowledge consumption)

Activation data feeds both concept relationship detection (frequently co-activated memories suggest relationships) and context-aware surfacing (activation patterns reveal which contexts trigger which concepts).

## Key Requirements

### Activation & Provenance
- Track memory reference events during sessions
- Compute activation score as a function of recency and frequency
- Enrich frontmatter without changing the file format (new optional fields, backward compatible)
- Staleness detector uses activation alongside age
- Distill uses activation to prioritize candidates

### Concept Relationships
- `specializes`/`generalizes` links in concept frontmatter
- Tension edges as a named relationship type
- Concept evolution log (append-only section or separate changelog)
- Contradiction-as-creation signal in distill Phase 2

### Context-Aware Surfacing
- Context tags derived from activation patterns
- Knowledge entries include context hints
- Filtering is advisory (Claude decides), not mandatory

## What This Does NOT Include

- **Embeddings or vector search** (stays parked in brainstorm #14, attic)
- **MCP server** (no infrastructure changes)
- **New commands** (enriches existing /memory:distill and sync hook)
- **Breaking changes** to the memory file format (new fields are optional)

## Relationship to Prior Work

| Prior Brainstorm | Status | Relationship |
|---|---|---|
| #12 plugin | spec-created (attic) | Foundation this builds on |
| #13 distill + concepts | spec-created (attic) | Activation feeds distill; concept relationships extend it |
| #14 semantic layer | parked (attic) | Stays parked; activation data will inform its future design |
| #15 snapshot detection | spec-created (attic) | Already folded into distill |
| #16 knowledge surfacing | spec-created (attic) | Context-aware surfacing extends it |
| #17 triage | spec-created (attic) | Activation data improves triage heuristics |

## Open Questions

- How to track memory references during sessions without adding overhead to the sync hook? Transcript analysis vs. explicit tracking
- Should activation scores be stored in each memory's frontmatter or in a separate index file?
- What decay function for activation? ACT-R uses power-law decay; simpler exponential might suffice
- Should concept evolution be tracked as an append-only section in the concept file or as a separate changelog file?
- When a contradiction generates a new higher-level concept, how should it relate to the two conflicting memories?

## References

- [research/memory-systems.md](../research/memory-systems.md) (landscape research)
- [research/SurfacesandEssences.pdf](../research/SurfacesandEssences.pdf) (Hofstadter & Sander)
- Brainstorms #12-17 in [attic/](attic/) (prior work)
- Specs 001-003 in [specs/](../specs/) (implemented features)
