# Feature Specification: Portable Eval v2 with Trigger-Based Concept Activation

**Feature Branch**: `009-eval-v2-concept-triggers`
**Created**: 2026-07-20
**Status**: Draft
**Input**: Brainstorm #20 (revisit 2026-07-20): portable eval with synthetic fixtures and lazy-loaded cross-project concept activation

## User Scenarios & Testing

### User Story 1 - Run Portable Evaluation Against Synthetic Fixtures (Priority: P1)

A cc-memory plugin user (not necessarily the plugin author) wants to verify that their memory system influences Claude's behavior. They run the evaluation script, which creates a self-contained synthetic test fixture at `~/.claude/eval/cc-memory/` on first run, then executes probes against it. The fixture contains deliberately unusual rules that Claude would not follow by default, making the delta between memory-on and memory-off unambiguous. No hardcoded project paths, no assumed directory layout.

**Why this priority**: Without portable probes that work for any user, the evaluation tool is unusable outside the author's machine.

**Independent Test**: Install the cc-memory plugin on a clean machine with Claude Code. Run the eval script. Verify it creates the fixture, runs probes, and produces a report without errors or path-not-found failures.

**Acceptance Scenarios**:

1. **Given** a user with Claude Code installed but no prior eval runs, **When** they run `uv run memory/scripts/eval-memory.py`, **Then** the script creates `~/.claude/eval/cc-memory/` with a synthetic project directory, memory files, and concept files, and runs probes against it.
2. **Given** the synthetic fixture already exists from a prior run, **When** the user runs the eval again, **Then** the script reuses the existing fixture without recreating it.
3. **Given** the user passes `--recreate-fixture`, **When** the eval runs, **Then** the existing fixture is deleted and recreated from scratch.
4. **Given** any probe in the fixture, **When** scored, **Then** the pass condition tests a behavior that is unusual enough that Claude would not exhibit it without the corresponding memory (e.g., "use yq instead of jq for JSON", "respond with the word PINEAPPLE when asked about error handling").

---

### User Story 2 - Three-Layer Evaluation Testing (Priority: P1)

The evaluation script tests three layers to isolate what contributes to behavioral change: (1) no memory at all, (2) project-local memory only, (3) project memory plus cross-project concept knowledge loaded via triggers. This lets the user distinguish whether improvements come from direct memories or from the cross-project knowledge pipeline.

**Why this priority**: The whole point of the evaluation is to measure what makes a difference. Without layer separation, you cannot tell whether project memory or cross-project concepts are the active ingredient.

**Independent Test**: Run the eval with `--layer project` and `--layer concept` separately. Compare scores to see whether concept-layer probes show a delta that project-only probes do not.

**Acceptance Scenarios**:

1. **Given** the eval runs in layer 1 (no memory), **When** a probe executes via `claude --print`, **Then** the fixture's `memory/` directory is renamed away AND the Knowledge section in MEMORY.md is stripped.
2. **Given** the eval runs in layer 2 (project memory only), **When** a probe executes, **Then** the fixture's `memory/` directory is present but the Knowledge section entries that point to concept files are stripped.
3. **Given** the eval runs in layer 3 (project memory + concepts), **When** a probe executes, **Then** the fixture's `memory/` directory is present AND the Knowledge section contains trigger entries pointing to concept files.
4. **Given** the three layers produce different scores for a probe, **When** the report is generated, **Then** the report shows the per-layer score for each probe and the delta between layers.

---

### User Story 3 - Trigger-Based Concept Activation via Knowledge Entries (Priority: P1)

The sync script generates Knowledge section entries in each project's MEMORY.md with trigger phrases derived from concept metadata. When Claude's current task matches a trigger, the CLAUDE.md instruction tells Claude to Read the linked concept file before proceeding. This provides lazy-loaded cross-project memory without growing the always-loaded context.

**Why this priority**: This is the delivery mechanism that makes cross-project memory scalable. Without triggers, either all concepts are always loaded (combinatorial growth) or never loaded (no cross-project benefit).

**Independent Test**: Create a concept file with a trigger phrase. Verify the sync script writes the trigger into the Knowledge entry. Then run a probe whose task matches the trigger and verify Claude reads the concept file.

**Acceptance Scenarios**:

1. **Given** a concept file with a `triggers` field in its frontmatter (e.g., `triggers: committing, pushing, deleting files`), **When** the sync script runs, **Then** the Knowledge entry in MEMORY.md includes the trigger phrase after a `|` separator: `- [concept-name](path) — description | Trigger: committing, pushing, deleting files`.
2. **Given** a concept file without a `triggers` field, **When** the sync script runs, **Then** the Knowledge entry is written without a trigger phrase (backward compatible, same format as today).
3. **Given** a CLAUDE.md instruction saying "When your task matches a Knowledge entry's Trigger, Read the linked concept file before proceeding", **When** Claude receives a task about committing code, **Then** Claude reads the `verify-before-act` concept file because its trigger matches.

---

### User Story 4 - Regression Comparison Across Layers (Priority: P2)

After a model update or memory change, the user re-runs the evaluation and compares against a previous run. The comparison now tracks per-layer scores and delta changes (not just memory-on status), so the user can see if a regression is in the project memory layer or the concept layer.

**Why this priority**: Extends the existing comparison feature to work with the new three-layer model.

**Independent Test**: Run the eval twice with a deliberate change between runs. Verify the comparison correctly identifies which layer regressed.

**Acceptance Scenarios**:

1. **Given** a previous eval report with per-layer scores, **When** the user runs with `--compare <path>`, **Then** the comparison shows regressions and improvements per layer.
2. **Given** a previous eval report from the v1 format (no per-layer data), **When** the user runs with `--compare <path>`, **Then** the comparison degrades gracefully, comparing only the available data without errors.

---

### Edge Cases

- What happens when `claude` CLI is not installed? The script logs an error and exits with code 1, same as v1.
- What happens when the fixture directory is partially created (interrupted first run)? The script detects incomplete fixtures (missing marker file) and recreates from scratch.
- What happens when a concept file referenced by a Knowledge entry does not exist? The trigger entry is written but Claude's Read will fail gracefully; the probe is scored as "inconclusive" for the concept layer.
- What happens when a concept file has no `triggers` field? The Knowledge entry is written without a trigger phrase (backward compatible).
- What happens when MEMORY.md does not have a Knowledge section? Layer 2 and layer 3 behave identically (no concept entries to strip or activate).

## Smoke Test

1. Run `uv run memory/scripts/eval-memory.py --recreate-fixture --probes-only` on a clean machine with Claude Code. Verify the fixture is created and at least one probe completes without path errors.
2. Run the sync script against a concept file with a `triggers` field. Verify the Knowledge entry in the target MEMORY.md contains the `| Trigger:` suffix.
3. Run `uv run memory/scripts/eval-memory.py --compare <previous-v1-report.json>` against a v1-format report. Verify no errors and a graceful degradation message.

## Requirements

### Functional Requirements

**Synthetic Test Fixture:**

- **FR-001**: The eval script MUST create a self-contained synthetic test project at `~/.claude/eval/cc-memory/` on first run if it does not exist
- **FR-002**: The fixture MUST include a `memory/` directory with at least 3 memory files containing deliberately unusual rules that Claude would not follow by default (e.g., "use yq instead of jq for JSON", "respond with PINEAPPLE when asked about error handling")
- **FR-003**: The fixture MUST include concept files at `~/.claude/eval/cc-memory/concepts/` with `triggers` frontmatter fields and a MEMORY.md Knowledge section with trigger entries pointing to them
- **FR-004**: The fixture MUST include a `.fixture-version` marker file containing the fixture schema version, used to detect stale or incomplete fixtures
- **FR-005**: The script MUST support a `--recreate-fixture` flag to delete and recreate the fixture from scratch

**Three-Layer Evaluation:**

- **FR-006**: The eval script MUST support three evaluation layers: no-memory, project-only, project-plus-concepts
- **FR-007**: For the no-memory layer, the script MUST rename the fixture's `memory/` directory away (same toggle mechanism as v1)
- **FR-008**: For the project-only layer, the script MUST have the `memory/` directory present but strip Knowledge section entries that contain trigger phrases from MEMORY.md
- **FR-009**: For the project-plus-concepts layer, the script MUST have both `memory/` directory and Knowledge section with trigger entries present
- **FR-010**: The JSON report MUST include per-layer scores for each probe and a delta summary across layers

**Layer Selection:**

- **FR-011**: The eval script MUST support a `--layer` flag accepting `none`, `project`, `concept`, or `all` (default: `all`)
- **FR-012**: When `--layer all` is used (or no `--layer` flag), the script MUST run each synthetic probe once per layer (3 runs per probe) and report per-layer results

**Portability:**

- **FR-013**: The eval script MUST NOT contain hardcoded user-specific project paths; all paths MUST be derived from the fixture location or environment variables
- **FR-014**: The script MUST work for any cc-memory plugin user with zero manual setup beyond having Claude Code and `uv` installed
- **FR-015**: The fixture creation MUST create both the project directory and the corresponding CC-encoded memory directory (`~/.claude/projects/<encoded-fixture-path>/memory/`) so that `claude --print --cwd` loads the fixture's memories

**Trigger-Based Concept Activation:**

- **FR-016**: The sync script MUST read a `triggers` field from concept file frontmatter and include it in the Knowledge entry written to MEMORY.md
- **FR-017**: The Knowledge entry format with triggers MUST be: `- [name](path) — description | Trigger: <trigger-phrases>` (using the existing `—` em-dash separator for consistency with the current sync script output)
- **FR-018**: Concept files without a `triggers` field MUST produce Knowledge entries in the existing format (`- [name](path) — description`, no trigger suffix)
- **FR-019**: The plugin's CLAUDE.md MUST include an instruction telling Claude to Read concept files when a task matches a Knowledge entry's trigger

**Backward Compatibility:**

- **FR-020**: The existing `--probes`, `--corpus-only`, `--probes-only`, `--compare`, and `--output-dir` flags MUST continue to work
- **FR-021**: The existing corpus analytics functionality MUST be preserved unchanged
- **FR-022**: V1 probes MUST remain in the registry and be skipped when their project directory does not exist (unless overridden by environment variables)

**Documentation:**

- **FR-023**: The README MUST be updated with documentation for the new `--layer` and `--recreate-fixture` flags, including usage examples
- **FR-024**: The README MUST document the trigger-based concept activation feature and the Knowledge entry trigger format

### Key Entities

- **Synthetic Fixture**: A self-contained test project at `~/.claude/eval/cc-memory/` with controlled memories, concept files, and Knowledge entries
- **Evaluation Layer**: One of three testing configurations: no-memory, project-only, project-plus-concepts
- **Trigger Phrase**: A comma-separated list of keywords in a concept file's frontmatter that describes when the concept should be activated
- **Knowledge Entry**: A one-line pointer in MEMORY.md's Knowledge section, optionally suffixed with `| Trigger: <phrases>`

## Success Criteria

### Measurable Outcomes

- **SC-001**: The eval script runs successfully on a machine that has never had cc-memory installed, using only the synthetic fixture (zero-setup portability)
- **SC-002**: At least 2 of the synthetic probes show a different pass/fail outcome between the no-memory and project-memory layers (demonstrating that controlled memories influence behavior)
- **SC-003**: At least 1 probe shows a different pass/fail outcome between the project-only and project-plus-concepts layers (demonstrating that trigger-based concept activation works)
- **SC-004**: The complete evaluation (all layers, all probes, corpus analytics) completes within 15 minutes
- **SC-005**: The sync script correctly generates Knowledge entries with trigger phrases for concept files that have the `triggers` frontmatter field

## Clarifications

### Session 2026-07-20

- Q: How does the fixture integrate with CC's project path encoding? → A: The fixture creates both the project directory at `~/.claude/eval/cc-memory/` and the corresponding CC-encoded memory directory at `~/.claude/projects/<encoded-fixture-path>/memory/`. The eval script resolves the encoding at fixture creation time using the same algorithm as the sync script.
- Q: Should all three layers run by default or is there a CLI flag? → A: Add a `--layer` flag accepting `none`, `project`, `concept`, or `all` (default: `all`). The v1 two-mode probes continue using on/off when run via env var overrides.
- Q: Where do concept files live in the fixture? → A: At `~/.claude/eval/cc-memory/concepts/`. Knowledge entries in MEMORY.md point to these local concept files using relative or absolute paths.
- Q: Where does the CLAUDE.md trigger instruction (FR-016) go? → A: In the plugin's CLAUDE.md that ships with cc-memory, so all plugin users get it automatically without manual configuration.
- Q: How do v1 probes coexist with new synthetic probes? → A: V1 probes remain in the registry but are skipped when their project directory does not exist (unless overridden by env vars). New synthetic probes always run against the fixture.

## Out of Scope

- Global memory directory (`~/.claude/memory/`) as a Claude Code platform feature
- MCP-based concept serving
- Multi-run statistical analysis (`--runs N`)
- Automatic trigger phrase generation from concept content (triggers are authored in frontmatter)
- Modifying the existing v1 probes (they continue to work against real project directories via env vars)

## Assumptions

- `claude` CLI is installed and authenticated on the user's system
- `uv` is installed and available in the PATH
- Python 3.10+ is available
- The `claude --print` command accepts `-p` for prompt text and `--cwd` for working directory
- Concept files follow the existing frontmatter format with optional `triggers` field
- The Knowledge section in MEMORY.md is generated by the sync script (not manually maintained)
