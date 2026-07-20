# Research: Memory System Evaluation

## R1: `claude --print` Invocation

**Decision**: Use `claude --print -p "<prompt>"` with `--cwd <dir>` to set working directory

**Rationale**: `claude --print` runs a single prompt non-interactively and returns the output to stdout. The `-p` flag passes the prompt inline. The `--cwd` flag sets the working directory so Claude loads the correct project's CLAUDE.md and memories.

**Alternatives considered**:
- Piping prompt via stdin: Less explicit, harder to debug
- Using the Claude API directly: Bypasses the CLI's context loading (CLAUDE.md, memories), which is exactly what we're testing

## R2: Memory Directory Toggle Mechanism

**Decision**: Rename `memory/` to `memory.disabled/` via `os.rename()`, wrapped in try/finally for guaranteed restore

**Rationale**: `os.rename()` is atomic on the same filesystem. The `.disabled` suffix makes it obvious what happened if the script crashes mid-run. The directory is at `~/.claude/projects/<encoded-path>/memory/`.

**Alternatives considered**:
- Moving to `/tmp`: Risk of data loss if system cleans tmp
- Symlinking to empty dir: More complex, no clear benefit
- Environment variable override: `claude` CLI doesn't support overriding memory location

## R3: Project Path Encoding

**Decision**: Resolve encoded project paths by scanning `~/.claude/projects/` directories and matching against known project paths

**Rationale**: Claude Code encodes project paths by replacing `/` with `-` and stripping the leading slash. For example, `/Users/rhuss/Development/context-engineering/cc-memory` becomes `-Users-rhuss-Development-context-engineering-cc-memory`. The script needs to map probe target directories to these encoded paths.

**Alternatives considered**:
- Hardcoding paths: Fragile, not portable
- Encoding algorithmically: Simple string replacement, but verify against actual directory names to catch edge cases

## R4: Scorer Pattern Matching

**Decision**: Use regex and string operations for all scorers; no NLP or LLM-based scoring

**Rationale**: Binary conditions (em-dash present/absent, "Here is" at start, jq operators in output) are best tested with deterministic string matching. LLM-based scoring would add cost, non-determinism, and circular dependency (using Claude to evaluate Claude).

**Alternatives considered**:
- LLM-as-judge: Adds API cost and non-determinism
- Structured output parsing: `claude --print` returns free text, not structured data

## R5: Corpus Analytics Data Sources

**Decision**: Scan two directories: `~/.claude/projects/*/memory/` for memories and `~/Obsidian/ro14nd/Claude-Memory/concepts/` for concepts. Use `OBSIDIAN_VAULT` env var for vault path override.

**Rationale**: These are the canonical locations established by the sync script. Reusing the same paths ensures consistency.

**Alternatives considered**:
- Only scanning CC memory dirs (missing concepts): Concepts are a key metric
- Scanning the full vault (too broad): Only concepts and insights are relevant

## R6: JSON Report Schema

**Decision**: Flat JSON structure with `metadata`, `probes`, `corpus`, and `comparison` top-level keys

**Rationale**: Simple structure that supports both programmatic consumption and human-readable formatting. Each probe result includes raw output for manual review when scoring is inconclusive.

**Alternatives considered**:
- Nested per-category grouping: Harder to iterate programmatically
- YAML output: JSON is more universal for tooling
