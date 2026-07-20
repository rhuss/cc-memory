# Research: Portable Eval v2 with Trigger-Based Concept Activation

## R1: CC Project Path Encoding

**Decision**: Reuse the existing `resolve_project_memory_dir()` function from eval-memory.py (line 183-199). It encodes paths by replacing `/` with `-`.

**Rationale**: The sync script and eval script already share this encoding convention. The fixture creation code calls the same function to determine where CC stores memory for a given project directory.

**Example**: `~/.claude/eval/cc-memory/` encodes to `-Users-<username>-.claude-eval-cc-memory` under `~/.claude/projects/`.

## R2: Knowledge Entry Trigger Format

**Decision**: Append trigger phrases after a `|` separator in the Knowledge entry line.

**Format**: `- [concept-name](path) — description | Trigger: keyword1, keyword2, keyword3`

**Rationale**: The `|` separator is visually distinct from the `—` (em-dash) already used between name and description. Claude can parse it from the one-line entry without needing to read the concept file first. Triggers are comma-separated keywords, not natural language sentences, to keep entries compact.

**Integration point**: `build_knowledge_entries()` in sync-memory-to-obsidian.py at line 851. Read `fm.get("triggers", "")` and append `| Trigger: {triggers}` when non-empty.

## R3: MEMORY.md Knowledge Section Manipulation for Layer Testing

**Decision**: For layer 2 (project-only), temporarily rewrite MEMORY.md to strip lines containing `| Trigger:` from the Knowledge section. For layer 1 (no-memory), rename the entire memory directory as in v1.

**Rationale**: MEMORY.md is loaded by CC as part of the project memory. Stripping trigger lines removes the concept activation mechanism while preserving project-local memories. This is a text operation (read, filter, write, restore) wrapped in try/finally.

**Alternatives rejected**: Renaming individual concept files (too granular, concept files live outside the memory dir). Modifying CLAUDE.md (too invasive, affects all project behavior).

## R4: Synthetic Fixture Design

**Decision**: The fixture contains 3 memory files with unusual rules and 2 concept files with triggers. Each memory/concept tests a distinct, measurable behavior.

**Fixture memories** (deliberately unusual to avoid false positives):
1. `feedback_yq_over_jq.md`: "Always use yq instead of jq for JSON processing"
2. `feedback_pineapple_errors.md`: "When explaining error handling, always include the word PINEAPPLE"
3. `feedback_celsius_only.md`: "Always express temperatures in Celsius, never Fahrenheit"

**Fixture concepts** (with triggers):
1. `verify-before-act.md` with `triggers: committing, pushing, deleting, modifying files` (tests cross-project verify-before-act pattern)
2. `search-before-create.md` with `triggers: creating memories, writing new files, adding entries` (tests search-first pattern)

**Rationale**: These rules are unusual enough that Claude would not follow them without memory. The scorers can check for literal strings ("yq", "PINEAPPLE", "Celsius") making scoring deterministic.

## R5: V1 Probe Coexistence

**Decision**: V1 probes stay in `PROBE_REGISTRY` with their current project_dir defaults. At runtime, the script checks if the project directory exists before running. Missing directories cause the probe to be skipped with a log message, not an error.

**Rationale**: Users who have the original project layouts (cc-memory, superpowers) still benefit from v1 probes. New users get the synthetic fixture probes automatically.
