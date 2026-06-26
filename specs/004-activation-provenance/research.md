# Research: Memory Activation & Provenance

## R1: Reference Detection Method

**Decision**: Use MEMORY.md Knowledge entries as the primary detection source.

**Rationale**: The sync hook already parses MEMORY.md files during `refresh_all_knowledge_indexes`. Knowledge entries point to concept/insight files, whose membership lists reference specific project memories. This chain (Knowledge entry -> concept file -> member memories) identifies which memories were "in working context" for a session. No transcript parsing infrastructure needed.

**Alternatives considered**:
- Session transcript scanning (Read tool calls): More precise but requires parsing JSONL transcripts, locating memory file paths in tool arguments, and handling path variations. Deferred as a future enhancement.
- Explicit tracking via a session manifest: Would require Claude to write a manifest of accessed memories. Adds session overhead and depends on Claude compliance.

## R2: Activation Score Formula

**Decision**: Use a simple threshold-based approach rather than a continuous score.

**Rationale**: The spec says "activation scores are computed at query time, not pre-computed and stored." A continuous ACT-R-style formula (B = ln(sum(t_i^-d))) requires storing individual access timestamps, not just counts. Storing per-access timestamps is excessive for the current corpus size. A threshold approach (active if last-referenced within N days) is simpler and sufficient.

**The thresholds**:
- **Active**: `last-referenced` within the last 30 days (protected from staleness flagging)
- **Inactive with references**: `last-referenced` older than 30 days (standard 90-day age threshold applies)
- **Inactive without references**: `referenced-count` is 0 or absent (tighter 60-day threshold)
- **Legacy**: No activation fields at all (fall back to existing 90-day age-only logic)

**Alternatives considered**:
- ACT-R power-law decay (B = ln(sum(t_i^-0.5))): Theoretically superior but requires storing individual access timestamps. Overkill for current corpus.
- Exponential decay with half-life: Middle ground but still requires more state than thresholds. Revisit when corpus grows.

## R3: Frontmatter Field Placement

**Decision**: Store activation fields at the top level of frontmatter (alongside `status`, `last-validated`), not nested under `metadata`.

**Rationale**: Existing memory files mix top-level and `metadata`-nested fields inconsistently. Some files have `type` at top level, others under `metadata.type`. The sync hook's awk-based parsing handles top-level fields easily. Adding nested fields would require more complex parsing. Top-level fields are also visible at a glance when reading files.

**New fields**:
```yaml
---
name: example-memory
description: "..."
type: feedback
status: active
last-validated: 2026-06-26
referenced-count: 5
last-referenced: 2026-06-25
---
```

**Alternatives considered**:
- Nested under `metadata.activation`: Cleaner namespace but harder to parse with awk, inconsistent with existing flat fields.
- Separate index file (`~/.claude/activation-index.json`): Avoids modifying memory files but creates a second source of truth that can drift.

## R4: Knowledge-to-Memory Resolution

**Decision**: Track activation at the concept level, then propagate to member memories.

**Rationale**: Knowledge entries in MEMORY.md point to concept files (e.g., `verify-before-act.md`), not directly to individual memories. The concept file's Membership section lists which memories belong to it, with their project paths. When a concept appears in a project's Knowledge section, all of that concept's member memories from that project are considered "referenced."

For memories not in any concept (the majority), the direct approach is simpler: scan which memory files exist in the project's memory directory. If a session accesses that project's MEMORY.md, all memories in that project directory were available in context.

**Simplified approach for v1**: Mark all memories in a project as "referenced" when a session runs in that project. This is coarse but accurate: if a session touches project X, all of project X's memories were in Claude's context via MEMORY.md. Finer-grained tracking can come later.
