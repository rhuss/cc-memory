# Feature Specification: Memory Triage Command

**Feature Branch**: `003-memory-triage`
**Created**: 2026-06-22
**Status**: Draft
**Input**: Brainstorm #17 - Memory Triage Command

## User Scenarios & Testing

### User Story 1 - Triage Questioned Memories to Zero (Priority: P1)

The user runs `/memory:triage` in any CC project. The command scans all project memory directories for questioned memories, auto-revalidates perpetual feedback memories, then presents remaining items one at a time for the user to keep or delete. After all items are processed, it syncs to Obsidian and reports what happened.

**Why this priority**: This is the core value proposition. Without it, questioned memories accumulate and the Obsidian review queue grows indefinitely.

**Independent Test**: Run `/memory:triage` with a mix of questioned feedback and project memories. Verify feedback memories are auto-resolved, project memories are presented interactively, and sync runs at the end.

**Acceptance Scenarios**:

1. **Given** 5 questioned memories (3 feedback type, 2 project type), **When** user runs `/memory:triage`, **Then** the 3 feedback memories are auto-revalidated (status set to active, last-validated updated), and the 2 project memories are presented one at a time for user decision.

2. **Given** a questioned memory the user chooses to keep, **When** user selects "keep", **Then** the memory's status is set to `active` and `last-validated` is updated to today's date.

3. **Given** a questioned memory the user chooses to delete, **When** user selects "delete", **Then** the memory file is physically removed from disk.

4. **Given** all questioned memories have been processed, **When** triage completes, **Then** the Obsidian sync runs automatically and a summary report is displayed.

---

### User Story 2 - Inspect Memory Before Deciding (Priority: P2)

During interactive triage, the user sees a compact preview (name, project, description, questioned-reason) but wants to read the full content before deciding. They select "show" to expand the memory body, then make their keep/delete decision.

**Why this priority**: Some memories need full context to evaluate. Without this, users would have to open files manually.

**Independent Test**: During triage, select "show" on a memory. Verify the full body is displayed. Then select keep or delete.

**Acceptance Scenarios**:

1. **Given** a questioned memory is presented with a compact preview, **When** user selects "show", **Then** the full memory body content is displayed.

2. **Given** the full body has been displayed, **When** user then selects "keep" or "delete", **Then** the appropriate action is taken and triage moves to the next item.

---

### User Story 3 - Triage Report (Priority: P3)

After triage completes, the user sees a summary showing how many memories were auto-resolved, how many were manually kept, how many were deleted, and the total remaining questioned count (should be zero).

**Why this priority**: Provides closure and confidence that the queue is clear.

**Independent Test**: Run triage on a mixed set. Verify the report counts match the actions taken.

**Acceptance Scenarios**:

1. **Given** triage processed 10 memories (6 auto-resolved, 2 kept, 2 deleted), **When** the report is displayed, **Then** it shows "Auto-resolved: 6, Kept: 2, Deleted: 2, Remaining: 0".

---

### Edge Cases

- What happens when no questioned memories exist? Display "No questioned memories found. Inbox zero!" and exit.
- What happens when all questioned memories are perpetual feedback? Auto-resolve all, show report, run sync. No interactive pass needed.
- What happens when a memory file has been deleted externally between scan and triage? Skip it silently with a note in the report.
- What happens when the sync script is not found? Warn but don't fail. Triage results are already applied to the source files.
- What happens when the user says "done" mid-triage? Exit early, report partial results (what was processed so far), and run sync on what was already resolved.

## Clarifications

### Session 2026-06-22

- Q: How should the type field be resolved when it appears in different frontmatter locations? → A: Check top-level `type:` first, fall back to `metadata.type:`. This matches existing skill conventions.
- Q: Should interactive triage items be ordered by project or by questioned-reason? → A: Group by project. Users think in terms of project context, not flag reason.
- Q: Should users be able to exit triage early? → A: Yes. "done" exits early, reports partial results, syncs what was processed.

## Requirements

### Functional Requirements

- **FR-001**: The command MUST scan all memory directories under `~/.claude/projects/*/memory/*.md` for files with `status: questioned` in frontmatter.
- **FR-002**: The command MUST classify each questioned memory as either "perpetual feedback" (auto-resolvable) or "needs review" (interactive).
- **FR-003**: The auto-resolution heuristic MUST classify type `feedback` memories as perpetual UNLESS the body contains time-sensitive indicators (version numbers, specific dates in YYYY format, project-state references like "current sprint", "after the migration", "v2.0", "3.x"). The type field MUST be resolved by checking top-level `type:` first, falling back to `metadata.type:`.
- **FR-004**: Auto-resolved memories MUST have their `status` set to `active` and `last-validated` set to today's date.
- **FR-005**: Interactive triage MUST present remaining memories grouped by project, with each memory showing: name, project (extracted from directory path), description, questioned-reason, and a one-line body preview (first non-frontmatter, non-blank line).
- **FR-006**: Interactive triage MUST offer three actions per memory: keep (revalidate), delete (remove file), show (display full body then re-prompt). The user MAY also say "done" to exit triage early; partial results are reported and sync runs on what was processed.
- **FR-007**: The command MUST support multiple `questioned-reason` values: `age`, `contradiction`, `orphan`.
- **FR-008**: After all memories are processed, the command MUST run the Obsidian sync script automatically.
- **FR-009**: After completion, the command MUST display a summary report with counts of auto-resolved, kept, deleted, and remaining questioned memories.
- **FR-010**: Memory file modifications (status changes) MUST use `sed` via Bash since memory files span multiple project directories outside the current project scope.
- **FR-011**: Memory file deletions MUST use `rm` via Bash.

### Key Entities

- **Questioned Memory**: A memory file with `status: questioned` in frontmatter. Has a `questioned-reason` field indicating why it was flagged.
- **Perpetual Feedback**: A feedback-type memory whose guidance is timeless (no version/date/project-state references). Can be auto-revalidated.

## Success Criteria

### Measurable Outcomes

- **SC-001**: A corpus with 15 questioned memories can be triaged to zero in under 2 minutes.
- **SC-002**: Auto-resolution correctly classifies perpetual feedback memories with no false positives (no time-sensitive feedback auto-resolved).
- **SC-003**: After triage and sync, the Obsidian "Memories Needing Review" Base view shows zero items.
- **SC-004**: No questioned memories remain in any project's memory directory after a complete triage run.

## Out of Scope

- Consolidation (merging duplicates, compressing verbose entries): handled by `/memory:distill`
- Contradiction detection: handled by `/memory:lint`
- Concept formation: handled by `/memory:distill` Phase 2
- Modifying the staleness detection hook itself
- Obsidian-side triage UI (changes flow CC to Obsidian, not reverse)

## Assumptions

- The sync script exists at the path discoverable via `find ~/.claude -name 'sync-memory-to-obsidian.sh'`.
- Memory files use standard frontmatter format with `status`, `questioned-reason`, `last-validated`, `type`, `name`, and `description` fields.
- The `type` field (either top-level or under `metadata.type`) reliably indicates the memory type for the auto-resolution heuristic.
- The Obsidian vault is accessible at the path configured in the plugin's `config.yaml`.
