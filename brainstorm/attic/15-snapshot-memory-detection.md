# Brainstorm #15: Snapshot Memory Detection

Date: 2026-06-19
Status: spec-created (folded into spec 001, distill Phase 1)

## Problem

Some memories are session snapshots, not durable knowledge. They capture point-in-time state (action items, sprint assessments, open questions, scores, TODO lists) that decays rapidly. The current distillation skill compresses these but doesn't detect the staleness problem itself.

Example: `project_agentops_architecture_may2026.md` contained "Open Questions for Next Session" with action items from 6 weeks ago, some already resolved. Compression made it shorter but preserved the stale content. The distill skill should have flagged this.

## Characteristics of Snapshot Memories

- **Action items / open questions**: "Write the ADR", "Update brainstorm with X", "TODO: implement Y"
- **Point-in-time assessments**: Sprint planning details, AgentReady scores, competitive star counts
- **Session-scoped context**: "Documents Created" lists, "PRs and Issues Created" tables
- **Temporal markers without updates**: "As of May 2026", "Current model:", "Sprint 5 Assessment"
- **Excessive detail for a memory**: Source file listings with line numbers, full auth mechanism tables

## What Distillation Should Do

During Phase 1 compression (Step 1.7), before compressing a verbose memory, classify it:

1. **Durable knowledge**: Architectural decisions, confirmed patterns, user preferences. Compress normally.
2. **Snapshot with durable parts**: Session logs that contain both decisions (keep) and ephemeral state (strip). Extract the durable parts, discard the rest.
3. **Pure snapshot**: Entirely point-in-time. Flag for review, suggest retirement or conversion to a project doc.

### Detection Heuristics

- Body contains "Open Questions", "TODO", "Next Steps", "Action Items" sections
- Body contains "Sprint N" or dated assessment headings
- Body has tables with scores, counts, or status columns that change over time
- Frontmatter `name` or `description` contains date references (month/year)
- Body size exceeds ~5KB (memories should be concise; large ones are often session dumps)
- Multiple H2 sections covering unrelated concerns (sign of a session log, not a focused memory)

### Proposed Distillation Behavior

When a snapshot memory is detected during compression:

1. Present the classification to the user: "This memory looks like a session snapshot from {date}. It contains {N} sections, of which {M} appear to be point-in-time state."
2. Offer options:
   - **Extract**: Pull out durable decisions into the compressed memory, discard ephemeral sections
   - **Retire**: Mark the whole memory as retired (the decisions live in other memories or project docs)
   - **Keep**: Leave as-is (user knows it's a snapshot and wants to preserve it)
3. For "Extract": show what would be kept vs. discarded before applying

## Open Questions

- Should this be a separate Phase 1 step (e.g., Step 1.4.5 between dedup and contradiction detection) or integrated into Step 1.7 (compression)?
- Should snapshot detection run before or after duplicate detection? (A snapshot might duplicate a more focused memory that already extracted the key decision.)
- Should we auto-detect "session overview" memories created by CC's auto-memory system and treat them differently from manually created memories?

## Related

- Brainstorm #13: Distillation and Concepts (parent feature)
- Brainstorm #14: Semantic Memory Layer (future infrastructure that could help with temporal decay detection)
