# Brainstorm: Handoff Document Memory Integration

**Date:** 2026-08-04
**Status:** active

## Problem Framing

The personal-skills project is building a `/handoff` skill that creates agent-authored session handoff documents at `~/.claude/handoffs/<project-slug>/`. These documents contain narrative session summaries: what happened, decisions made, unfinished work, and contextual notes.

The cc-memory system currently operates on atomic facts (user preferences, project state, feedback). Handoff documents contain a different kind of knowledge: coherent session narratives with embedded facts, decisions, and context that the atomic memory model doesn't capture.

The question is whether `memory:sync` (or a new `memory:distill` capability) should mine handoff documents for durable facts worth persisting as CC memories, bridging the gap between session-scoped narratives and long-lived atomic knowledge.

## Approaches Considered

### A: Sync mines consumed handoffs

When `memory:sync` runs, it also scans `~/.claude/handoffs/*/consumed/` for handoff documents. For each document, it extracts durable facts (project decisions, user preferences revealed during the session, reference information) and creates or updates CC memories. The handoff document itself stays in the consumed directory unchanged.

- Pros: Low coupling (sync just reads files), handoff skill doesn't need to know about memories, incremental adoption
- Cons: Sync becomes more complex, risk of creating duplicate memories from similar handoffs

### B: Distill processes handoffs as a separate pass

A new `memory:distill` subcommand (or extension to the existing distill) specifically targets handoff documents. It runs independently of sync, with its own schedule or on-demand. It produces a "session learnings" memory type that's richer than atomic facts but more structured than the raw handoff.

- Pros: Clean separation of concerns, can be tuned independently
- Cons: Another command to remember, another workflow

### C: Handoff skill writes memories directly

The `/handoff` skill itself, at the end of writing the handoff document, also creates/updates CC memories for any durable facts it identified during the session.

- Pros: Facts are captured immediately, no delayed processing
- Cons: Tight coupling between handoff skill and memory system, handoff skill needs deep knowledge of memory conventions

## Decision

No decision reached yet. This brainstorm captures the idea for future exploration after the handoff skill itself is built and validated. Approach A (sync mines consumed handoffs) is the likely starting point due to low coupling.

## Key Requirements

- Handoff documents must be treated as read-only input (never modified by the memory system)
- Extracted memories should be traceable back to their source handoff
- Deduplication against existing memories is essential (handoffs may repeat known facts)
- The integration should not create noise (only extract genuinely durable, non-obvious facts)

## Open Questions

- What makes a fact in a handoff "durable" vs. ephemeral? Can this be heuristic-based?
- Should extracted memories get a `source: handoff` metadata field for traceability?
- How to handle contradictions between handoff-extracted facts and existing memories?
- Should this integration wait until the handoff skill has been used for a while to understand what content handoffs actually contain in practice?
