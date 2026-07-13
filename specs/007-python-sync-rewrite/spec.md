# Feature Specification: Python Sync Script Rewrite

**Feature Branch**: `007-python-sync-rewrite`
**Created**: 2026-07-10
**Status**: Draft
**Input**: Rewrite sync-memory-to-obsidian.sh as a single-file Python script for reliability

## User Scenarios & Testing

### User Story 1 - Reliable Memory Sync on Session End (Priority: P1)

A Claude Code user finishes a session. The SessionEnd hook fires and syncs all new or changed memory files to the Obsidian vault. If any single phase (staleness detection, activation tracking, etc.) encounters an error, the remaining phases still execute and complete successfully.

**Why this priority**: This is the core purpose of the script and the primary motivation for the rewrite. Silent failures in the bash version mean memories are lost silently.

**Independent Test**: Run the sync script against a test memory directory with intentionally broken staleness config. Verify that sync, MOC generation, and knowledge indexing still complete despite the staleness error.

**Acceptance Scenarios**:

1. **Given** a memory directory with 3 new files since last sync, **When** the sync script runs, **Then** all 3 files appear in the Obsidian vault with correct frontmatter transformation and wikilink injection.
2. **Given** one phase (e.g., staleness detection) raises an exception, **When** the sync script runs, **Then** the error is logged with full context, the remaining phases execute, and the log shows which phase failed and which succeeded.
3. **Given** no files have changed since last sync, **When** the sync script runs, **Then** housekeeping tasks (distillation check, knowledge index refresh) still execute and the log records "No changed files, housekeeping only".

---

### User Story 2 - Frontmatter Transformation (Priority: P1)

Memory files with YAML frontmatter are transformed during sync: fields are added (project, aliases, tags), the body receives wikilink injection, and the output file is valid Obsidian-compatible markdown.

**Why this priority**: Frontmatter parsing is the most fragile part of the bash script (sed/awk patterns). A real YAML parser eliminates an entire class of bugs.

**Independent Test**: Create a memory file with complex frontmatter (nested lists, special characters, multiline values). Sync it and verify the output has correct frontmatter and body content.

**Acceptance Scenarios**:

1. **Given** a memory file with standard frontmatter (name, description, type), **When** synced, **Then** the output file has added fields (project, aliases, tags, date-created) and the body is preserved with wikilinks injected.
2. **Given** a memory file with a `status: questioned` field, **When** synced, **Then** the output includes the questioned status and any questioned-reason field.
3. **Given** a memory file with special characters in frontmatter values, **When** synced, **Then** the YAML is parsed and re-emitted correctly without corruption.

---

### User Story 3 - Activation Tracking and Staleness Detection (Priority: P2)

The script tracks which memories were referenced in recent sessions (activation) and flags memories that haven't been validated recently or belong to inactive projects (staleness). These lifecycle operations update frontmatter fields in-place.

**Why this priority**: Activation and staleness drive the memory lifecycle. They must work correctly but are secondary to the core sync.

**Independent Test**: Set up a memory file with `last-validated` date older than the configured threshold. Run the script and verify it gets flagged as `status: questioned`.

**Acceptance Scenarios**:

1. **Given** a project directory with recent session transcripts, **When** activation tracking runs, **Then** memories in that project have their `referenced-count` incremented and `last-referenced` updated.
2. **Given** a memory file with `last-validated` older than the age threshold, **When** staleness detection runs, **Then** the file's status is updated to `questioned` with an appropriate `questioned-reason`.
3. **Given** a project with no session transcripts in the configured inactivity period, **When** project activity check runs, **Then** memories in that project are flagged as questioned due to project inactivity.

---

### User Story 4 - MOC Generation and Knowledge Indexing (Priority: P2)

After syncing files, the script generates a Map of Contents (MOC) file organizing all synced memories by project and type. It also refreshes knowledge index sections in each project's MEMORY.md file with concept cross-references.

**Why this priority**: MOC and knowledge indexes provide navigability. They enhance value but are not critical path.

**Independent Test**: Sync a set of memory files across 3 projects. Verify the MOC file lists all memories grouped by project, and each project's MEMORY.md has an updated Knowledge section.

**Acceptance Scenarios**:

1. **Given** synced memories across multiple projects, **When** MOC generation runs, **Then** a MOC file is created in the vault with memories grouped by project, each with wikilinks and descriptions.
2. **Given** concept files with membership lists, **When** knowledge index refresh runs, **Then** each project's MEMORY.md has a `## Knowledge` section listing relevant concepts with descriptions.
3. **Given** a concept file referencing memories from a project, **When** the concept's membership changes, **Then** the next sync updates the project's knowledge index accordingly.

---

### User Story 5 - Context Tagging (Priority: P3)

The script reads a context configuration and tags memories with activity-type labels based on detected patterns in session transcripts and memory content.

**Why this priority**: Context tagging is the newest feature (spec 006) and adds metadata enrichment on top of the core sync.

**Independent Test**: Configure context rules matching specific keywords. Create a memory and a session transcript containing those keywords. Run sync and verify the memory receives the expected context tags.

**Acceptance Scenarios**:

1. **Given** a contexts configuration with keyword-based rules, **When** context tagging runs against a memory file matching a rule, **Then** the memory's frontmatter `contexts` field is updated with the matching context tag.
2. **Given** a memory file already tagged with contexts, **When** the context configuration changes, **Then** the next sync updates the tags to reflect the new configuration.

---

### Edge Cases

- What happens when the Obsidian vault directory does not exist? The script logs an error and exits gracefully without crashing.
- What happens when two sync processes run simultaneously? The file lock prevents concurrent execution; the second process logs "Could not acquire lock" and exits cleanly.
- What happens when a memory file has malformed YAML frontmatter? The file is skipped with a warning logged, and sync continues with remaining files.
- What happens when the lock file is stale (older than timeout)? The stale lock is removed and a new lock is acquired.
- What happens when the `.last-sync` file does not exist? All memory files are treated as changed (full sync).
- What happens when `uv` is not installed? The hook invocation fails at the shell level with a clear "command not found" error.

## Requirements

### Functional Requirements

- **FR-001**: Script MUST be a single Python file with `# /// script` inline metadata declaring dependencies
- **FR-002**: Script MUST be invocable via `uv run memory/scripts/sync-memory-to-obsidian.py` from the SessionEnd hook
- **FR-003**: Script MUST provide 1:1 functional parity with all 35 functions in the bash version (34 named functions + main)
- **FR-004**: Script MUST isolate each processing phase in its own try/except block so that a failure in one phase does not prevent other phases from executing
- **FR-005**: Script MUST log all operations using Python's `logging` module to daily rotating log files at `~/.claude/logs/memory-sync-YYYY-MM-DD.log`
- **FR-006**: Script MUST rotate log files by deleting entries older than 7 days
- **FR-007**: Script MUST prevent concurrent execution using a directory-based lock mechanism with configurable timeout (default: 60 seconds)
- **FR-008**: Script MUST parse and emit YAML frontmatter using a proper YAML library, not regex or string manipulation
- **FR-009**: Script MUST support incremental sync (only files newer than `.last-sync` timestamp) and full sync (when `.last-sync` does not exist)
- **FR-010**: Script MUST transform memory file frontmatter during sync: add project name, aliases, tags, and date-created fields
- **FR-011**: Script MUST inject wikilinks into memory file bodies by scanning configured vault directories for matching note titles
- **FR-012**: Script MUST generate a Map of Contents (MOC) file organizing synced memories by project
- **FR-013**: Script MUST detect stale memories based on age threshold and project inactivity, flagging them as `status: questioned`
- **FR-014**: Script MUST track memory activation (reference counts, last-referenced dates) based on session transcript analysis
- **FR-015**: Script MUST tag memories with context labels based on configurable keyword-matching rules
- **FR-016**: Script MUST refresh knowledge index sections in each project's MEMORY.md with concept cross-references
- **FR-017**: Script MUST check whether distillation should be suggested based on memory counts and recency
- **FR-018**: Script MUST extract project names from Claude Code's encoded directory paths (e.g., `-Users-rhuss-Work-projects-kagenti` to `kagenti`)
- **FR-019**: Script MUST read configuration from `~/.claude/plugins/*/memory/*/config/contexts.yml` for context-aware surfacing rules
- **FR-020**: Script MUST handle the `OBSIDIAN_VAULT` environment variable for vault path override (default: `~/Obsidian/ro14nd/`)

### Key Entities

- **Memory File**: A markdown file with YAML frontmatter in `~/.claude/projects/*/memory/`, representing a stored memory (user, feedback, project, or reference type)
- **Synced File**: The transformed copy of a memory file in the Obsidian vault, with enriched frontmatter and injected wikilinks
- **MOC (Map of Contents)**: An auto-generated index file grouping all synced memories by project
- **MEMORY.md**: Per-project index file containing a Knowledge section with concept cross-references
- **Concept File**: A file in the vault's concepts directory describing a cross-project pattern with membership lists
- **Contexts Config**: A YAML configuration file defining keyword-based rules for activity-type tagging

## Success Criteria

### Measurable Outcomes

- **SC-001**: All sync operations that succeed in the bash version also succeed in the Python version (100% functional parity)
- **SC-002**: When any single phase fails, the remaining phases complete successfully and the log clearly identifies the failed phase, the error, and which phases succeeded
- **SC-003**: Sync completes within the same time envelope as the bash version (under 5 seconds for typical workloads of 50-200 memory files)
- **SC-004**: Zero silent failures: every error is logged with sufficient context to diagnose the root cause without rerunning with debug flags
- **SC-005**: Frontmatter round-trip accuracy: YAML values including special characters, multiline strings, and nested structures are preserved correctly through parse-transform-emit

## Clarifications

### Session 2026-07-10

- Q: Should the script handle file permission errors specially (e.g., unreadable memory files, read-only vault)? → A: No special handling. The script operates on user-owned files; permission errors surface as standard OS exceptions logged by the phase-level error handling.

## Assumptions

- Python 3.10+ is available on the user's system (required by `uv`)
- `uv` is installed and available in the PATH (project standard per CLAUDE.md)
- The Obsidian vault follows the existing directory structure (`Claude-Memory/` subdirectory with project-named folders)
- The memory file format (YAML frontmatter delimited by `---`, followed by markdown body) is stable
- The existing YAML library (`PyYAML`) is sufficient for frontmatter parsing; round-trip preservation of comments is not required since the script transforms frontmatter (adds/modifies fields) rather than preserving it verbatim. Key ordering in emitted frontmatter is not required to match the original, but a consistent ordering (e.g., alphabetical or definition-order) is preferred for readability
- The mkdir-based locking mechanism is sufficient for preventing concurrent runs (no need for `fcntl` or external lock libraries)
- Session transcript files (.jsonl) continue to be stored at `~/.claude/projects/<project-id>/*.jsonl`
