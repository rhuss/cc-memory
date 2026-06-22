# Feature Specification: Knowledge Surfacing in Sessions

**Feature Branch**: `002-knowledge-surfacing`
**Created**: 2026-06-20
**Status**: Draft
**Input**: Brainstorm #16 - Knowledge Surfacing in Sessions

## User Scenarios & Testing

### User Story 1 - Knowledge Index in MEMORY.md (Priority: P1)

A developer runs `/memory:distill` on a corpus with existing concepts and insights. After distillation completes, each project's MEMORY.md that has memories participating in a concept or insight gains a `## Knowledge` section with one-line entries pointing to the relevant knowledge files. The next time the developer starts a CC session in that project, Claude sees the knowledge entries and can read the full files on demand when a matching situation arises.

**Why this priority**: Without the knowledge index, concepts and insights are invisible to CC sessions. This is the core feature that makes distillation useful beyond Obsidian browsing.

**Independent Test**: Run `/memory:distill` on a corpus with at least one concept that has members from multiple projects. Verify that each participating project's MEMORY.md contains a `## Knowledge` section with an entry for that concept. Start a new CC session in one of those projects and verify the knowledge entry is visible in context.

**Acceptance Scenarios**:

1. **Given** a concept file `verify-before-act.md` with core members from projects cc-deck, agent-eval-harness, and cc-spex, **When** distillation completes Phase 3, **Then** the MEMORY.md files for cc-deck, agent-eval-harness, and cc-spex each contain a `## Knowledge` entry with the concept name, one-line description, and path to the concept file.
2. **Given** an insight file `insight-testing-patterns.md` with `source-projects: [cc-blog, cc-spex]` in its frontmatter, **When** distillation completes Phase 3, **Then** the MEMORY.md files for cc-blog and cc-spex each contain a `## Knowledge` entry for that insight.
3. **Given** a project with no memories participating in any concept or insight, **When** distillation completes, **Then** that project's MEMORY.md does NOT receive a `## Knowledge` section.

---

### User Story 2 - Autonomous Consolidation at SessionEnd (Priority: P1)

A developer works across several projects over two weeks. At the end of each CC session, the sync hook automatically performs lightweight consolidation: refreshes the `## Knowledge` section in each project's MEMORY.md based on current concept and insight files. The developer never runs `/memory:distill` manually during this period, yet the knowledge index stays current as concepts gain or lose members.

**Why this priority**: Without autonomous refreshing, knowledge entries go stale between manual distillation runs. The system must evolve automatically over time.

**Independent Test**: Create a new concept manually in the concepts directory with membership referencing a project. Run the sync hook. Verify the project's MEMORY.md is updated with the new knowledge entry.

**Acceptance Scenarios**:

1. **Given** a new concept file was added to the concepts directory since the last sync, **When** the SessionEnd hook runs, **Then** the `## Knowledge` section in relevant project MEMORY.md files is refreshed to include the new concept.
2. **Given** a concept file was deleted or its membership changed to exclude a project, **When** the SessionEnd hook runs, **Then** the stale knowledge entry is removed from that project's MEMORY.md.
3. **Given** the sync hook runs with no changes to knowledge files, **When** the hook completes, **Then** existing `## Knowledge` sections are unchanged and no unnecessary file writes occur.

---

### User Story 3 - Unified Knowledge Types (Priority: P2)

A developer has accumulated concepts, insights, and (in future) beliefs. All three types appear in the same `## Knowledge` section in MEMORY.md, distinguished only by their frontmatter `type` field. Claude reads the section and can follow links to any type without needing to know what kind of knowledge it is reading.

**Why this priority**: Unifying the surfacing mechanism prevents the index from growing separate sections per type, which would not scale as new knowledge types are added.

**Independent Test**: Create one concept file and one insight file that both reference the same project. Run distillation. Verify both appear in the same `## Knowledge` section, each on one line with its path.

**Acceptance Scenarios**:

1. **Given** a project with one relevant concept and one relevant insight, **When** distillation writes the knowledge index, **Then** both entries appear under a single `## Knowledge` heading (not separate `## Concepts` and `## Insights` sections).
2. **Given** a knowledge entry in MEMORY.md, **When** Claude reads the linked file, **Then** the file's frontmatter `type` field distinguishes whether it is a concept, insight, or belief.

---

### User Story 4 - Project-Relevance Filtering (Priority: P2)

A developer has 30 concepts across 15 projects. Each project's MEMORY.md only shows the concepts that have members from that project. A project with 3 participating concepts sees 3 knowledge entries, not 30.

**Why this priority**: Without filtering, MEMORY.md would accumulate every concept in the corpus, bloating the context window and diluting relevance.

**Independent Test**: Create 5 concepts, 3 of which reference project A and 2 of which reference project B but not A. Run distillation. Verify project A's MEMORY.md has exactly 3 knowledge entries.

**Acceptance Scenarios**:

1. **Given** 5 concepts where 3 have project A in their membership, **When** distillation writes project A's knowledge index, **Then** exactly 3 entries appear.
2. **Given** a concept that lists project X as a peripheral member (not core or related), **When** distillation writes project X's knowledge index, **Then** the concept still appears (peripheral members are included).
3. **Given** a concept with no members from project Y, **When** distillation writes project Y's knowledge index, **Then** no entry for that concept appears.

---

### Edge Cases

- What happens when MEMORY.md already has a `## Knowledge` section from a prior run? The section is regenerated completely (replaced, not appended).
- What happens when MEMORY.md does not exist? Create it with just the `## Knowledge` section.
- What happens when a concept file is malformed (missing frontmatter, no membership section)? Skip it with a warning, do not include in the knowledge index.
- What happens when the Obsidian vault path is misconfigured? The sync hook validates `vault_path` at startup and warns if the directory does not exist.
- What happens when two knowledge entries have the same name? Include both with their full paths to disambiguate.

## Requirements

### Functional Requirements

- **FR-001**: The distill skill MUST write a `## Knowledge` section to each relevant project's MEMORY.md after Phase 2 (concept formation) completes.
- **FR-002**: Each knowledge entry MUST be a single line: `- [name](path) — one-line description`.
- **FR-003**: The knowledge index MUST include entries for concepts, insights, and future beliefs through the same format.
- **FR-004**: Knowledge entries MUST only appear in a project's MEMORY.md if that project has memories in the knowledge file's membership or source-projects list.
- **FR-005**: The `## Knowledge` section MUST be regenerated completely on each write (idempotent replacement, not incremental append).
- **FR-006**: The SessionEnd sync hook MUST refresh the `## Knowledge` section in all project MEMORY.md files on every run.
- **FR-007**: Knowledge file paths in entries MUST be absolute paths resolvable from any project directory.
- **FR-008**: The autonomous consolidation MUST NOT resolve contradictions, form new concepts, or merge concepts (these remain interactive via `/memory:distill`).
- **FR-009**: The `## Knowledge` section MUST coexist with existing MEMORY.md content without overwriting memory index entries.
- **FR-010**: The autonomous knowledge refresh MUST add no more than 2 seconds to the SessionEnd hook execution time.

### Key Entities

- **Knowledge Entry**: A single line in the `## Knowledge` section of MEMORY.md, pointing to a knowledge file (concept, insight, or belief) with name and description.
- **Knowledge File**: A markdown file in the Obsidian vault with frontmatter containing `type: concept|insight|belief`, membership or source-projects metadata, and a body describing the knowledge.
- **Project MEMORY.md**: The `~/.claude/projects/<project>/memory/MEMORY.md` index file auto-loaded by CC at session start.

## Success Criteria

### Measurable Outcomes

- **SC-001**: After running `/memory:distill` on a corpus with concepts, every project that participates in at least one concept has a `## Knowledge` section in its MEMORY.md within the same command execution.
- **SC-002**: The `## Knowledge` section adds no more than one line per knowledge entry (context cost is proportional to the number of relevant knowledge items, not their content).
- **SC-003**: After 10 sessions across 5 projects (without manual distillation), the knowledge index reflects all concept membership changes made during those sessions.
- **SC-004**: A developer can start a new CC session and see knowledge entries relevant to that project without any manual action beyond having run distillation at least once.

## Clarifications

### Session 2026-06-20

- Q: How does concept membership format (`cc-deck/feedback_deep_review.md`) map to CC's directory structure (`-Users-rhuss-Development-ai-cc-deck-cc-deck`)? → A: Use the sync script's existing `extract_project_name()` function which converts CC encoded directory names to short project names. The knowledge index writer must apply the same conversion when matching concept members to projects.
- Q: How does the knowledge refresh interact with the existing MOC generation in the sync script? → A: They are independent mechanisms. MOC indexes synced files in Obsidian for browsing; the knowledge index surfaces knowledge entries in CC sessions via MEMORY.md. No coordination needed.

## Assumptions

- The Obsidian vault path is stable and does not change between sessions.
- Concept files follow the format established in spec 001 (frontmatter with name, type, status, membership section with project references).
- Insight files have `source-projects` in their frontmatter listing contributing project names.
- The MEMORY.md file format tolerates a `## Knowledge` section being added or replaced without breaking existing memory index entries above it.
- The autonomous consolidation adds no more than 2 seconds to the SessionEnd hook execution time.
- Beliefs are a future knowledge type; the format supports them but this spec does not implement belief creation or confidence scoring.
