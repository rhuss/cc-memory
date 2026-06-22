# Brainstorm Overview

Last updated: 2026-06-22

## Sessions

| # | Date | Topic | Status | Spec | Issue |
|---|------|-------|--------|------|-------|
| 12 | 2026-06-01 | cc-memory-plugin | active | - | - |
| 13 | 2026-06-17 | distillation-and-concepts | active | - | - |
| 14 | 2026-06-17 | semantic-memory-layer | parked | - | - |
| 15 | 2026-06-19 | snapshot-memory-detection | active | - | - |
| 16 | 2026-06-20 | knowledge-surfacing | active | - | - |
| 17 | 2026-06-22 | memory-triage | active | - | - |

## Open Threads

- Exact heuristic for "perpetual feedback" auto-revalidation classification (from #17)
- Should /memory:lint set questioned status with contradiction/orphan reasons automatically? (from #17)
- Should triage support a --project filter? (from #17)
- Detect and handle snapshot memories during distillation (from #15)
- Autonomous consolidation at SessionEnd vs interactive distill split (from #16)
- Knowledge section format and project-relevance filtering (from #16)
- Belief confidence threshold for Knowledge section surfacing (from #16)
- Concept file frontmatter schema design (from #13)
- How to track concept evolution across distillation runs (from #13)
- Threshold tuning for automatic distillation suggestion (from #13)
- Handling corpora too large for Claude's context window (from #13)
- Interaction between concepts and entity resolution flow (from #13)
- Whether concepts should sync back into CC's memory system (from #13)
- Markdown backend wikilink support (from #12)
- Multiple simultaneous backend support (from #12)
- Backend migration tooling (from #12)
- Plugin instruction injection mechanism for CLAUDE.md sections (from #12)

## Parked Ideas

- Semantic memory layer with embeddings, vector search, MCP server (#14)
  Reason: Build the file-based concept system first (#13) to understand usage patterns before designing infrastructure
