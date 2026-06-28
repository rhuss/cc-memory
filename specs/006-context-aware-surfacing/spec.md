# Feature Specification: Context-Aware Knowledge Surfacing

**Feature Branch**: `006-context-aware-surfacing`
**Created**: 2026-06-28
**Status**: Draft
**Input**: Brainstorm #18 (Memory Enrichment Layer), Spec: Context-Aware Surfacing

## User Scenarios & Testing

### User Story 1 - Context Hints in Knowledge Entries (Priority: P1)

As a cc-memory user, I want each knowledge entry in MEMORY.md to include a brief context hint describing when the concept is relevant, so that Claude can skip entries that do not match the current task without reading the full concept file.

**Why this priority**: This is the core feature. Without context hints, Claude must either read every concept file or guess relevance from the one-line description. Adding context hints reduces token overhead and improves relevance filtering on every session start.

**Independent Test**: After a sync run, each knowledge entry in MEMORY.md should include a parenthetical context hint alongside the description, derived from the concept's `contexts` field.

**Acceptance Scenarios**:

1. **Given** a concept file with `contexts: [writing, reviewing]` in its frontmatter, **When** the sync hook writes the Knowledge section in MEMORY.md, **Then** the knowledge entry includes the context hint (e.g., `— description (when: writing, reviewing)`).
2. **Given** a concept file with no `contexts` field in its frontmatter, **When** the sync hook writes the Knowledge section, **Then** the knowledge entry is written without a context hint (backward compatible, same format as today).
3. **Given** a concept file with `contexts: []` (empty list), **When** the sync hook writes the Knowledge section, **Then** the knowledge entry is written without a context hint.
4. **Given** a knowledge entry with a context hint, **When** Claude starts a session and reads MEMORY.md, **Then** Claude can use the context hint to decide whether to read the full concept file based on the current task.

---

### User Story 2 - Context Derivation from Activation Patterns (Priority: P2)

As a cc-memory user, I want the distill command to automatically derive context tags for concepts based on how and where the concept's member memories have been referenced, so that context hints are populated from real usage data rather than manual tagging.

**Why this priority**: Manual context tagging would be tedious and would not scale. Deriving contexts from activation data (which sessions triggered which memories) makes the system self-maintaining.

**Independent Test**: After running `/memory:distill`, a concept whose members are predominantly referenced during debugging tasks should gain a `contexts` field containing `debugging`.

**Acceptance Scenarios**:

1. **Given** a concept whose member memories have `last-referenced` dates that cluster during sessions involving code debugging (as detected by session transcript analysis or project type), **When** distill runs, **Then** the concept's frontmatter gains a `contexts` field with relevant tags (e.g., `[debugging, code-review]`).
2. **Given** a concept whose member memories are referenced across many different activity types with no clear pattern, **When** distill runs, **Then** the concept either receives no `contexts` field or receives a broad tag like `general`.
3. **Given** a concept that already has a manually-set `contexts` field, **When** distill runs, **Then** the existing contexts are preserved and new ones are merged (not overwritten).

---

### User Story 3 - Context Tags on Individual Memories (Priority: P3)

As a cc-memory user, I want individual memory files to accumulate context tags based on the types of sessions where they are referenced, so that the context data is available for concept-level aggregation during distillation.

**Why this priority**: Concept-level context hints (P2) depend on memory-level context data. This story provides the raw data that distill aggregates into concept contexts.

**Independent Test**: After several sync runs across sessions involving different activities (writing, debugging, reviewing), a frequently-referenced memory should have a `contexts` field listing the activity types where it was referenced.

**Acceptance Scenarios**:

1. **Given** a memory file with no `contexts` field, **When** the sync hook runs after a session where the memory was referenced and the session involved writing activity, **Then** the memory's frontmatter gains `contexts: [writing]`.
2. **Given** a memory file with `contexts: [writing]`, **When** the sync hook runs after a session involving debugging where the same memory was referenced, **Then** the memory's `contexts` becomes `[writing, debugging]` (appended, no duplicates).
3. **Given** a memory file that was NOT referenced during a session, **When** the sync hook runs, **Then** the memory's `contexts` field remains unchanged.

---

### User Story 4 - Insight Context Hints (Priority: P3)

As a cc-memory user, I want insight files (cross-project analysis notes) to also carry context hints in their knowledge entries, so that insights are surfaced with the same context-awareness as concepts.

**Why this priority**: Insights are already surfaced in the Knowledge section. Giving them context hints maintains consistency and prevents insights from being irrelevant noise in the Knowledge section.

**Independent Test**: An insight file with a `contexts` field should produce a knowledge entry with a context hint, following the same format as concept entries.

**Acceptance Scenarios**:

1. **Given** an insight file with `contexts: [architecture, planning]` in its frontmatter, **When** the sync hook writes the Knowledge section, **Then** the insight's knowledge entry includes `(when: architecture, planning)`.
2. **Given** an insight file with no `contexts` field, **When** the sync hook writes the Knowledge section, **Then** the entry appears without a context hint (backward compatible).

---

### Edge Cases

- What happens when a concept has dozens of context tags? Limit to the 5 most frequent contexts to keep knowledge entries concise.
- What happens when the session activity type cannot be determined? The sync hook skips context tagging for that session (no-op, does not add tags).
- What happens when a memory's `contexts` list grows very large over time? Cap at 8 tags per memory; drop the least-recently-added tag when adding a new one.
- What happens during the first sync after this feature is deployed? Existing memories and concepts lack `contexts` fields, so knowledge entries appear without context hints (same as today). Context data accumulates over subsequent sessions.
- What happens when two sync runs execute concurrently and both try to update the same memory's `contexts` field? The existing atomic locking mechanism (per the constitution's idempotent sync requirement) prevents concurrent writes. If a lock cannot be acquired, the sync run skips context tagging for that file and retries on the next run.

---

### Out of Scope

- Automatic pruning or expiration of stale context tags (tags persist until the cap forces eviction).
- Context-based automatic memory deletion or archival.
- Multi-user or team-level context tracking (contexts reflect a single user's activity patterns).
- Weighting or ranking knowledge entries by context relevance score (hints are advisory text only).

## Error Handling

- **EH-001**: If the session transcript cannot be parsed or is unavailable, the sync hook MUST skip context tagging entirely for that session and proceed with the rest of the sync operation (no-op for context, not a fatal error).
- **EH-002**: If a memory file has malformed frontmatter that cannot be parsed, the sync hook MUST skip updating that file's `contexts` field, log a warning, and continue processing other files. The malformed file MUST NOT be modified.
- **EH-003**: If the `contexts` section is missing from config.yaml, the sync hook MUST use the default vocabulary and an empty skill mapping (defaulting all activity detection to "general"). No error is raised.
- **EH-004**: If a frontmatter write fails (e.g., file permissions), the sync hook MUST skip that file and continue. Data integrity of the original file MUST be preserved.
- **EH-005**: If the distill command encounters a concept with member memories that have conflicting or unparseable `contexts` fields, it MUST skip context derivation for that concept and report the issue, rather than writing partial or incorrect data.

## Requirements

### Functional Requirements

- **FR-001**: The sync hook MUST read the `contexts` field from concept frontmatter when building knowledge entries and append it as a parenthetical hint in the MEMORY.md Knowledge section.
- **FR-002**: The knowledge entry format with context hints MUST be: `- [name](path) — description (when: tag1, tag2)`.
- **FR-003**: When a concept or insight has no `contexts` field or an empty list, the knowledge entry MUST be written in the existing format without a context hint.
- **FR-004**: The sync hook MUST detect the current session's activity type by parsing skill invocations from the session transcript (reusing spec 004's transcript scanning infrastructure) and mapping them to activity types via a configurable lookup table in config.yaml. If no skills were invoked or no mapping matches, the activity type defaults to "general".
- **FR-005**: The sync hook MUST update the `contexts` field in referenced memory files by appending the detected activity type, maintaining a deduplicated list capped at 8 entries.
- **FR-006**: The distill skill MUST aggregate `contexts` from a concept's member memories using frequency-based union: collect all context tags, count occurrences, and keep tags that appear in at least 2 member memories (or all tags if the concept has fewer than 3 members).
- **FR-007**: The distill skill MUST merge derived context tags with any existing manually-set `contexts` on the concept, preserving manual entries.
- **FR-008**: Context tags MUST use a controlled vocabulary of activity types: `writing`, `debugging`, `reviewing`, `implementing`, `configuring`, `planning`, `researching`, `refactoring`. The vocabulary and skill-to-activity-type mappings MUST be stored in config.yaml under a `contexts` section.
- **FR-009**: All new frontmatter fields MUST be optional and backward compatible. Memories, concepts, and insights without `contexts` fields MUST continue to work with all existing commands.
- **FR-010**: Knowledge entries for insight files MUST follow the same context hint format as concept entries.
- **FR-011**: If the `contexts` section in config.yaml is missing or malformed, the sync hook MUST fall back to the hardcoded default vocabulary and an empty skill mapping. This MUST NOT cause the sync to fail.

### Key Entities

- **Context Tag**: A short string from a controlled vocabulary that describes an activity type (e.g., `writing`, `debugging`). Stored as a list in the `contexts` frontmatter field of memories, concepts, and insights.
- **Knowledge Entry**: A single line in MEMORY.md's Knowledge section linking to a concept or insight. Gains an optional parenthetical context hint.
- **Activity Type**: The detected category of work being performed during a session. Derived from heuristics (skill names, file types, command patterns) and mapped to the controlled vocabulary.

## Success Criteria

### Measurable Outcomes

- **SC-001**: After 10+ sync runs across varied session types, concept files accumulate context tags that reflect their actual usage patterns (at least 3 of 5 concepts have non-empty `contexts` fields).
- **SC-002**: Knowledge entries with context hints provide sufficient information for Claude to determine relevance without reading the linked concept file. Verification: given 5 concept files with context hints, Claude correctly identifies which concepts to read for a given task type in at least 4 of 5 cases based on the hint alone.
- **SC-003**: All existing memories, concepts, and insights without `contexts` fields continue to work without modification (zero migration required).
- **SC-004**: The context hint text in knowledge entries adds no more than 30 characters per entry on average (keeping MEMORY.md compact).
- **SC-005**: The sync hook's context detection and tagging adds less than 1 second of overhead per session end.

## Clarifications

### Session 2026-06-28

- Q: How does the sync hook determine the session's activity type? → A: Use skill invocations detected in the session transcript as the primary signal. Map each invoked skill to an activity type via a lookup table in config.yaml. Fall back to "general" if no skills were invoked or no mapping exists.
- Q: How does distill combine memory-level contexts into concept-level contexts? → A: Frequency-based union — collect all context tags from member memories, count occurrences, keep tags that appear in at least 2 member memories (or all tags if the concept has fewer than 3 members).
- Q: What session data does the sync hook read to detect activity types? → A: Reuse the same transcript scanning infrastructure built for activation tracking (spec 004). Parse skill invocation patterns from the transcript alongside the existing memory-reference detection.
- Q: Where is the activity type vocabulary stored and how is it extended? → A: Add a `contexts` section to config.yaml with a `vocabulary` list and a `skill_mapping` dictionary that maps skill name patterns to activity types.
- Q: When a concept has multiple context tags, what order are they displayed in the knowledge entry hint? → A: Alphabetical order for deterministic output. The cap of 5 tags per knowledge entry applies.

## Assumptions

- The sync hook has access to enough session context (via transcript or invoked skills) to classify the session's activity type. If classification fails, the hook degrades gracefully by skipping context tagging.
- The controlled vocabulary of 8 activity types is sufficient for initial deployment. The vocabulary can be extended via config.yaml in future iterations.
- Context hints are advisory. Claude reads them as guidance but retains full discretion to read any concept file regardless of the hint. No enforcement mechanism is needed.
- Spec 004 (activation-provenance) is already deployed, so `referenced-count` and `last-referenced` fields are available in memory frontmatter. Context tagging extends the same activation tracking infrastructure.
- Spec 005 (concept-relationships) is already deployed, so concept frontmatter may include `specializes`, `generalizes`, and `tensions` fields alongside the new `contexts` field.
- The current scale (~5 concepts, ~50-100 memories, ~10 projects) does not require optimized lookup structures. Simple list operations on `contexts` fields are sufficient.
