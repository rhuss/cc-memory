# Brainstorm Overview

Last updated: 2026-07-10

## Sessions

| # | Date | Topic | Status | Spec | Issue |
|---|------|-------|--------|------|-------|
| 18 | 2026-06-26 | memory-enrichment-layer | spec-created | 004, 005, 006 | - |
| 19 | 2026-07-02 | global-selective-memory | active | - | - |
| 20 | 2026-07-02 | memory-evaluation | active | - | - |
| 21 | 2026-07-10 | sync-script-python-rewrite | active | - | - |

## Archived Sessions (attic/)

| # | Date | Topic | Status | Spec | Issue |
|---|------|-------|--------|------|-------|
| 12 | 2026-06-01 | cc-memory-plugin | spec-created | 001-003 | - |
| 13 | 2026-06-17 | distillation-and-concepts | spec-created | 001 | - |
| 14 | 2026-06-17 | semantic-memory-layer | parked | - | - |
| 15 | 2026-06-19 | snapshot-memory-detection | spec-created | 001 | - |
| 16 | 2026-06-20 | knowledge-surfacing | spec-created | 002 | - |
| 17 | 2026-06-22 | memory-triage | spec-created | 003 | - |

## Open Threads

- Global MEMORY.md bootstrapping: the file needs to exist before any session, but sync runs at session end (from #19)
- Cap for global knowledge entries: too many defeats selectivity (from #19)
- Should workspace navigation be a separate mechanism or folded into global knowledge? (from #19)
- Can "memory prevented an error" be detected automatically, or does it require human judgment? (from #20)
- How to isolate memory effect from CLAUDE.md for A/B testing? (from #20)
- Can Claude Code sessions be run programmatically for evaluation? (from #20)
- Evaluation approach proposals not yet explored: before/after replay, living instrumentation, corpus analytics, synthetic benchmarks (from #20)
- Frontmatter library choice: PyYAML vs ruamel.yaml for round-trip preservation (from #21)
- File lock implementation: mkdir-based vs fcntl/filelock (from #21)
- Test strategy for single-file Python script (from #21)

## Parked Ideas

- Semantic memory layer with embeddings, vector search, MCP server (#14, attic)
  Reason: Build file-based enrichments first to understand usage patterns before designing infrastructure
