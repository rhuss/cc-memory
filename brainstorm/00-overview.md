# Brainstorm Overview

Last updated: 2026-08-04

## Sessions

| # | Date | Topic | Status | Spec | Issue |
|---|------|-------|--------|------|-------|
| 18 | 2026-06-26 | memory-enrichment-layer | spec-created | 004, 005, 006 | - |
| 19 | 2026-07-02 | global-selective-memory | active | - | - |
| 20 | 2026-07-02 | memory-evaluation | active | 008 | - |
| 21 | 2026-07-10 | sync-script-python-rewrite | spec-created | 007 | - |
| 22 | 2026-08-04 | handoff-memory-integration | active | - | - |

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

- Should the global index include project-specific memories promoted by activation, or only concepts and insights? (from #19)
- What metrics would be convincing to someone who has never used the system? (from #20)
- How does the evaluation approach change when global selective memory (#19) is implemented? (from #20)
- What trigger phrase format works reliably for Claude? Keyword list vs. natural language description (from #20 revisit 2026-07-20)
- Should the eval fixture include real concept files or synthetic ones? (from #20 revisit 2026-07-20)
- How to score "concept was loaded" vs. "concept influenced the output"? (from #20 revisit 2026-07-20)
- Does the CLAUDE.md instruction for concept loading need to be project-specific or global? (from #20 revisit 2026-07-20)
- Should sync mine consumed handoff docs for durable facts? Wait until handoff skill is validated first? (from #22)
- How to distinguish durable facts from ephemeral session context in handoff documents? (from #22)

## Closed Threads (2026-07-20)

- ~~Exact `claude --print` invocation flags and working directory per probe~~ → Resolved in spec 008 (from #20 revisit)
- ~~Whether probes need a synthetic test project~~ → Yes, synthetic fixture at `~/.claude/eval/cc-memory/` (from #20 revisit 2026-07-20)
- ~~How to handle non-determinism~~ → Single run for v1, deferred to future (from #20 revisit)
- ~~Cross-project memory mechanism~~ → Trigger-in-MEMORY.md with lazy loading, not concept file injection or MCP (from #20 revisit 2026-07-20)

## Closed Threads (2026-07-14, 2026-07-16)

- ~~Frontmatter library: PyYAML vs ruamel.yaml~~ → PyYAML chosen (spec 007: round-trip comment preservation not needed)
- ~~File lock: mkdir-based vs fcntl/filelock~~ → mkdir-based chosen (spec 007: sufficient for concurrent run prevention)
- ~~Test strategy for single-file Python~~ → pytest with acceptance scenarios per user story (spec 007)
- ~~Can "memory prevented an error" be detected automatically?~~ → No. Chose Replay Probes over Living Instrumentation (#20: counterfactual detection is ambiguous)
- ~~Isolate memory effect from CLAUDE.md?~~ → Rename `memory/` directory, keep CLAUDE.md. Delta is the memory effect (#20)
- ~~Run sessions programmatically?~~ → Yes, via `claude --print`. Probe catalog uses this (#20)
- ~~Unexplored evaluation approaches~~ → Decision made: Replay Probes + corpus analytics. Other approaches considered and deferred (#20)
- ~~One-time study or ongoing?~~ → Both. Dual-purpose: blog material + reusable regression suite (#20 revisit)
- ~~Global MEMORY.md bootstrapping~~ → Sync hook creates file on first run. First session has no global knowledge (acceptable cold-start) (#19)
- ~~Cap for global knowledge entries~~ → Target <20 entries (#19)
- ~~Workspace navigation separate or folded in?~~ → Folded into global knowledge (Approach A chosen, Approach B deferred) (#19)

## Parked Ideas

- Semantic memory layer with embeddings, vector search, MCP server (#14, attic)
  Reason: Build file-based enrichments first to understand usage patterns before designing infrastructure
