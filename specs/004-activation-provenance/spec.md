# Feature Specification: Memory Activation & Provenance

**Feature Branch**: `004-activation-provenance`
**Created**: 2026-06-26
**Status**: Draft
**Input**: Brainstorm #18 (Memory Enrichment Layer), Spec: Activation & Provenance

## User Scenarios & Testing

### User Story 1 - Memory Usage Tracking (Priority: P1)

As a cc-memory user, I want the system to automatically track how often and when each memory is referenced during sessions, so that frequently-used memories are recognized as valuable and rarely-used ones are identified for review.

**Why this priority**: Without usage tracking data, none of the other activation features can function. This is the data collection foundation.

**Independent Test**: After a session where Claude reads specific memories from the Knowledge section, the referenced memories should have updated `referenced-count` and `last-referenced` fields in their frontmatter.

**Acceptance Scenarios**:

1. **Given** a memory file with no activation fields, **When** the sync hook runs after a session where that memory was referenced, **Then** the memory's frontmatter gains `referenced-count: 1` and `last-referenced: 2026-06-26`.
2. **Given** a memory file with `referenced-count: 3` and `last-referenced: 2026-06-20`, **When** the sync hook runs after a session where that memory was referenced twice, **Then** `referenced-count` becomes `5` and `last-referenced` becomes today's date.
3. **Given** a memory file that was NOT referenced during a session, **When** the sync hook runs, **Then** the memory's activation fields remain unchanged.
4. **Given** a memory file with no activation fields, **When** any cc-memory command reads it, **Then** the command still functions correctly (backward compatibility).

---

### User Story 2 - Activation-Aware Staleness Detection (Priority: P2)

As a cc-memory user, I want the staleness detector to consider how frequently a memory is used (not just its age) when deciding whether to flag it as questioned, so that heavily-used memories are not flagged simply because they are old.

**Why this priority**: This directly improves the user experience by reducing false-positive staleness flags on memories that are still actively useful.

**Independent Test**: A memory that is 120 days old but referenced 10 times in the last month should NOT be flagged as stale, while a memory that is 60 days old but has never been referenced SHOULD be flagged.

**Acceptance Scenarios**:

1. **Given** a memory with `last-validated` 100 days ago but `referenced-count: 15` and `last-referenced` within the last 30 days, **When** the staleness detector runs, **Then** the memory is NOT flagged as questioned.
2. **Given** a memory with `last-validated` 45 days ago but `referenced-count: 0` (or no activation fields), **When** the staleness detector runs, **Then** the memory IS flagged as questioned with reason "inactive" (never referenced).
3. **Given** a memory with `last-validated` 100 days ago and `last-referenced` 80 days ago, **When** the staleness detector runs, **Then** the memory IS flagged as questioned (old age AND inactive).
4. **Given** a memory with no activation fields at all (pre-existing memory), **When** the staleness detector runs, **Then** the memory falls back to the existing age-only logic (90-day threshold).

---

### User Story 3 - Activation Data in Distillation (Priority: P3)

As a cc-memory user, I want the distill command to use activation data when identifying concept candidates, so that frequently co-referenced memories across projects are automatically surfaced as potential patterns.

**Why this priority**: This makes concept formation smarter by using real usage data instead of relying solely on the LLM scanning the full corpus.

**Independent Test**: When running `/memory:distill`, memories that have been referenced across 3+ projects should be highlighted as concept candidates in the distillation output.

**Acceptance Scenarios**:

1. **Given** a memory pattern (e.g., "always validate before acting") that appears in memories referenced across 4 different projects, **When** distill runs, **Then** the distill output highlights these memories as high-priority concept candidates.
2. **Given** memories with low activation scores (referenced 0-1 times), **When** distill runs, **Then** these memories are still analyzed but deprioritized compared to highly-activated ones.

---

### User Story 4 - Session Provenance (Priority: P3)

As a cc-memory user, I want each memory to record which session created it, so that I can trace the origin of any memory back to the conversation that produced it.

**Why this priority**: Provenance supports debugging and trust. Knowing where a memory came from helps evaluate its reliability during triage.

**Independent Test**: A newly created memory should have a `created-in-session` field in its frontmatter that matches the current session ID.

**Acceptance Scenarios**:

1. **Given** Claude creates a new memory during a session, **When** the memory file is written, **Then** it contains `created-in-session: <session-id>` in its frontmatter (using the existing `originSessionId` field if available, or adding a new one).
2. **Given** a memory that already has an `originSessionId` in its metadata, **When** the activation tracking runs, **Then** the existing provenance is preserved (not overwritten).

---

### Edge Cases

- What happens when the sync hook cannot determine which memories were referenced? Fall back to no-op (don't update activation fields).
- What happens when a memory file has corrupted or unparseable frontmatter? Skip that file and continue processing others.
- What happens when `referenced-count` is very large (hundreds)? No special handling needed; the number is informational.
- What happens during the first sync after this feature is deployed? All existing memories lack activation fields, so the staleness detector uses age-only fallback for those memories.

## Requirements

### Functional Requirements

- **FR-001**: The sync hook MUST detect which memories were referenced during a session using two sources: (1) checking which memory names appear in the project's MEMORY.md Knowledge section, and (2) scanning the session transcript for Read tool calls that accessed memory files.
- **FR-002**: The sync hook MUST update `referenced-count` (cumulative integer) and `last-referenced` (YYYY-MM-DD date) in the frontmatter of each referenced memory.
- **FR-003**: New frontmatter fields MUST be optional and backward compatible. Memories without activation fields MUST continue to work with all existing commands.
- **FR-004**: The staleness detector MUST compute an activation score combining recency (`last-referenced`) and frequency (`referenced-count`) to supplement the existing age-based threshold.
- **FR-005**: The staleness detector MUST fall back to age-only logic for memories that lack activation fields.
- **FR-006**: The staleness detector MUST NOT flag a memory as stale if its activation score indicates recent active use, regardless of the `last-validated` age.
- **FR-007**: The staleness detector MUST flag memories with zero references (referenced-count is 0 or absent) at a 60-day threshold instead of the current 90-day age threshold.
- **FR-008**: The distill skill MUST read activation data when prioritizing memories for concept candidate detection.
- **FR-009**: The distill skill MUST highlight memories referenced across 3+ distinct projects as high-priority concept candidates.
- **FR-010**: Session provenance MUST be preserved using the existing `originSessionId` metadata field (already present in CC-created memories).

### Key Entities

- **Memory File**: A markdown file with YAML frontmatter in `~/.claude/projects/<project>/memory/`. Gains new optional frontmatter fields: `referenced-count`, `last-referenced`.
- **Activation Score**: A computed value (not stored) derived from `referenced-count` and `last-referenced` that represents how "hot" a memory is. Used by the staleness detector and distill.
- **Session Transcript**: The CC session conversation log, analyzed by the sync hook to determine which memories were accessed.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Actively-used memories (referenced 5+ times in the last 30 days) are never flagged as stale, regardless of their `last-validated` age.
- **SC-002**: Memories never referenced since creation are flagged for review within 60 days instead of the current 90 days.
- **SC-003**: After 3+ sync runs across different projects, the distill command identifies cross-project concept candidates using activation data.
- **SC-004**: All existing memories (without activation fields) continue to work without any manual migration or modification.
- **SC-005**: The sync hook's activation tracking adds less than 2 seconds of overhead per session end.

## Clarifications

### Session 2026-06-26

- Q: How should the sync hook detect which memories were referenced during a session? → A: Two-source detection: (1) check which memory names appear in the project's MEMORY.md Knowledge section (loaded at session start), and (2) scan the session transcript for Read tool calls that accessed memory files. MEMORY.md-based detection is the primary signal; transcript scanning is supplementary.
- Q: What constitutes a "reference" to a memory? → A: A memory is referenced if its name appears in the project's MEMORY.md Knowledge section (indicating it was available in working context) or if the memory file was explicitly read during the session (detectable via Read tool entries in the transcript).
- Q: What is the specific threshold for flagging inactive memories more aggressively (FR-007)? → A: 60 days for memories with zero references (referenced-count is 0 or absent), compared to the existing 90-day threshold for age-only staleness.

## Assumptions

- The sync hook has access to enough session context (via transcript or MEMORY.md) to determine which memories were referenced. If transcript access is unavailable, the system degrades gracefully.
- The `originSessionId` metadata field already present in CC-created memories serves as adequate session provenance; no new field is needed for provenance tracking.
- Activation scores are computed at query time (by the staleness detector and distill), not pre-computed and stored, keeping the storage format simple.
- The current memory corpus is small enough that activation tracking does not require a separate index file; frontmatter fields in each memory file are sufficient.
- The activation score formula does not need to match ACT-R's power-law decay precisely; a simpler exponential or linear decay is acceptable as long as it distinguishes active from inactive memories.
