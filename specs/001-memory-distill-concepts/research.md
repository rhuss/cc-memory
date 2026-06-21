# Research: Memory Distillation and Concept Formation

**Date**: 2026-06-17
**Spec**: [spec.md](spec.md)

## Key Decisions

### Distillation as a Claude Skill (not a script)

**Decision**: Distillation runs entirely as a Claude skill (SKILL.md), not as a bash script or MCP server.

**Rationale**: The core value (analogical reasoning, pattern recognition across memories) requires Claude's reasoning capabilities. Bash scripts can do mechanical operations (dedup by exact match, staleness flagging) but cannot identify structural analogies across domains. The corpus size (~40-80 memories) fits comfortably within Claude's context window.

**Alternatives considered**:
- Bash script pipeline: Too crude for concept formation. Would only catch exact duplicates.
- MCP server with embeddings: Right architecture for scale but premature. Deferred to brainstorm #14.

### Concept file format mirrors existing conventions

**Decision**: Concept files use the same frontmatter pattern as memory and insight files (YAML between `---` delimiters), with concept-specific fields added.

**Rationale**: The sync hook, MOC generator, and wikilink injector all parse frontmatter. Using the same conventions means these tools work with concepts without modification (only the MOC generator needs a new section).

### Rename dream to distill

**Decision**: Replace `/memory:dream` with `/memory:distill`. The command name comes from Hofstadter's "Surfaces and Essences" framework: distillation extracts the essence from the surface of concrete memories.

**Rationale**: "Dream" is Anthropic's marketing term for background memory consolidation. "Distill" more accurately describes what the command does and connects to the theoretical framework driving the design.

### Sequential contradiction resolution

**Decision**: Contradictions are presented to the user one at a time, not in batch.

**Rationale**: Each contradiction requires context from both memories (project, type, body) to make an informed decision. Batch presentation overwhelms and leads to hasty choices.

### Suggestion via global MEMORY.md

**Decision**: Distillation suggestions are written to `~/.claude/MEMORY.md` (global, not project-scoped).

**Rationale**: Distillation is cross-project. A suggestion in a project-scoped MEMORY.md would only be seen when working in that specific project. The global MEMORY.md is loaded in every session regardless of project. Context cost is negligible (one line).

## Existing Code Analysis

### Sync hook (sync-memory-to-obsidian.sh)

The hook already has: file locking, incremental sync via `.last-sync` timestamp, frontmatter parsing, MOC generation, staleness detection, and project name extraction. The distillation suggestion mechanism adds a parallel tracking file (`.last-distill`) and one conditional write to `~/.claude/MEMORY.md`.

### Lint skill (memory/skills/lint/SKILL.md)

The lint skill already scans all project memory directories, filters by lifecycle status, and identifies contradictions, orphans, and gaps. Distillation's consolidation phase does similar scanning but takes action (merge, compress) rather than just reporting. The lint skill remains read-only per FR-011.

### Dream stub (memory/skills/dream/SKILL.md)

The dream stub describes planned behavior that aligns with what distill will implement. The stub can be cleanly replaced.
