# Feature Specification: Concept Relationships and Evolution

**Feature Branch**: `005-concept-relationships`
**Created**: 2026-06-26
**Status**: Draft
**Input**: Brainstorm #18 (Memory Enrichment Layer), Spec: Concept Relationships

## User Scenarios & Testing

### User Story 1 - Concept Hierarchy Links (Priority: P1)

As a cc-memory user, I want concepts to formally declare their relationships to other concepts (specialization, generalization) in their frontmatter, so that the system knows "search-before-create" is a specialization of "verify-before-act" and can use that relationship for knowledge surfacing and distillation.

**Why this priority**: Hierarchies are the foundation for all other relationship types. The existing concepts already have informal prose references ("A specialization of verify-before-act") that need to be formalized.

**Independent Test**: After running distill, concept files should have a `relationships` section in their frontmatter listing specializes/generalizes links to other concepts.

**Acceptance Scenarios**:

1. **Given** the concept "search-before-create" already notes in its Related Concepts section that it is "a specialization of verify-before-act," **When** distill runs, **Then** the concept file gains a `relationships` frontmatter field with `specializes: [verify-before-act]` and the "verify-before-act" concept gains `generalizes: [search-before-create]`.
2. **Given** two concepts with no existing relationship, **When** distill detects that one concept's pattern is a narrower application of another's, **Then** it proposes the relationship to the user before adding it.
3. **Given** a concept with `specializes: [verify-before-act]` in its frontmatter, **When** the knowledge surfacing system writes entries to a project's MEMORY.md, **Then** if "verify-before-act" is relevant to the project, "search-before-create" is also considered relevant (inherited relevance).

---

### User Story 2 - Tension Edges (Priority: P2)

As a cc-memory user, I want the system to identify and record when two concepts apply in the same context but pull in different directions, so that Claude can navigate trade-offs explicitly instead of applying one concept while ignoring the other.

**Why this priority**: Tension edges capture the most valuable design knowledge: where principles conflict and judgment is needed. This is where Hofstadter's "inter-category sliding" creates new understanding.

**Independent Test**: After distill identifies that "pipeline-discipline" and "respect-user-state" both apply when a destructive action is part of a pipeline, the concept files should record this tension with a description of the boundary.

**Acceptance Scenarios**:

1. **Given** two concepts that share members and whose patterns can conflict in practice, **When** distill runs, **Then** it identifies the tension and adds a `tensions` entry to both concept files with a description of the context where they conflict.
2. **Given** a concept with a tension edge to another concept, **When** Claude encounters a situation matching both concepts, **Then** the tension description is available in the concept file to help Claude navigate the trade-off.
3. **Given** two concepts with no shared members and no contextual overlap, **When** distill runs, **Then** no tension edge is proposed between them.

---

### User Story 3 - Concept Evolution Tracking (Priority: P2)

As a cc-memory user, I want each concept to track how its membership and strength change across distillation runs, so that I can see whether a concept is growing (becoming a core principle) or shrinking (splitting into more specific sub-concepts).

**Why this priority**: Evolution data reveals whether the concept system is converging on stable principles or needs restructuring.

**Independent Test**: After multiple distillation runs, each concept's Evolution section should have timestamped entries showing membership count changes and any structural changes (new members, lost members, relationship changes).

**Acceptance Scenarios**:

1. **Given** a concept with 5 members from the previous distillation, **When** distill runs and finds 2 new memories that match the pattern, **Then** the Evolution section gains a new timestamped entry recording the change from 5 to 7 members with the new members listed.
2. **Given** a concept that lost 2 members (memories were deleted or no longer match), **When** distill runs, **Then** the Evolution section records the membership decrease and notes which members were lost.
3. **Given** a concept that has been stable across 3+ distillation runs (no membership changes), **When** distill runs, **Then** the Evolution section records "Stable (no changes)" rather than omitting the entry.

---

### User Story 4 - Contradiction as Creative Signal (Priority: P3)

As a cc-memory user, I want the distill process to treat contradictions between memories as potential signals for new concept formation, so that conflicting advice ("always split PRs" vs. "prefer bundled PRs for refactors") can generate a higher-level concept that reconciles both.

**Why this priority**: This is the most Hofstadter-aligned feature. In "Surfaces and Essences," productive tension between categories is how new, deeper categories emerge. However, it builds on hierarchies and tension edges.

**Independent Test**: When distill encounters a contradiction flagged by lint, it should ask whether a new concept reconciles both positions before simply resolving the contradiction.

**Acceptance Scenarios**:

1. **Given** two memories that contradict each other (e.g., "prefer small PRs" and "bundle related changes"), **When** distill encounters this contradiction during Phase 1, **Then** before asking the user to resolve it, distill asks: "Could a higher-level concept reconcile both? For example, 'scope PRs by coherence, not size.'"
2. **Given** the user accepts a reconciling concept, **When** distill processes the acceptance, **Then** a new concept is created with both original memories as core members and the reconciliation as the pattern description.
3. **Given** the user rejects the reconciling concept and chooses to scope the memories instead, **When** distill processes the rejection, **Then** the contradiction is resolved normally (scoping) and no new concept is created.

---

### Edge Cases

- What happens when a concept's only specialization is deleted? The `generalizes` link is removed from the parent concept during the next distill run.
- What happens when a circular hierarchy is proposed (A specializes B, B specializes A)? The distill skill rejects circular relationships and warns the user.
- What happens when tension edges accumulate beyond 3 per concept? All valid tensions are preserved; there is no artificial limit.
- What happens when a concept has zero members after evolution? It is flagged as `questioned` per the existing lifecycle rules (concept viability threshold: 2 sources from 2 projects).

## Requirements

### Functional Requirements

- **FR-001**: The distill skill MUST detect hierarchical relationships between concepts by comparing their patterns and membership overlap. A concept whose pattern is a narrower application of another's pattern is a specialization.
- **FR-002**: Concept files MUST support `specializes` and `generalizes` fields in their frontmatter, each containing a list of concept names (wikilink-compatible slugs).
- **FR-003**: Hierarchical relationships MUST be bidirectional: if A specializes B, then B must list A under `generalizes`. Distill MUST maintain both sides.
- **FR-004**: The distill skill MUST detect tension edges between concepts that share members and whose patterns can conflict in the same context.
- **FR-005**: Concept files MUST support a `tensions` field in their frontmatter, each entry containing the other concept's name and a brief description of the conflict boundary.
- **FR-006**: The distill skill MUST update the Evolution section of each concept file at every distillation run, recording membership count changes, new/lost members, and relationship changes with a timestamp.
- **FR-007**: When the Evolution section shows a concept has been stable for 3+ consecutive runs, the entry MUST record "Stable" rather than omitting the entry.
- **FR-008**: During Phase 1 contradiction resolution, the distill skill MUST offer to create a reconciling concept before defaulting to simple resolution (scoping or retiring).
- **FR-009**: New frontmatter fields (`specializes`, `generalizes`, `tensions`) MUST be optional and backward compatible. Concepts without these fields MUST continue to work with all existing commands.
- **FR-010**: Knowledge surfacing MUST consider hierarchy when determining project relevance: if a parent concept is relevant to a project, its specializations are also considered relevant.

### Key Entities

- **Concept File**: A markdown file in `concepts/` with YAML frontmatter. Gains new optional fields: `specializes`, `generalizes`, `tensions`.
- **Hierarchy Link**: A named directional relationship between two concepts (specializes/generalizes). Stored as frontmatter lists.
- **Tension Edge**: A bidirectional relationship between two concepts that can conflict, with a description of the conflict boundary. Stored in `tensions` frontmatter.
- **Evolution Entry**: A timestamped record in the concept's Evolution section tracking membership changes per distillation run.

## Success Criteria

### Measurable Outcomes

- **SC-001**: After distillation, all existing informal relationship references in concept files (prose mentions of "specialization of X" or "shares members with Y") are formalized as frontmatter fields.
- **SC-002**: At least one tension edge is identified between existing concepts within the first distillation run after this feature ships (the pipeline-discipline vs. respect-user-state tension already exists in prose).
- **SC-003**: Every distillation run produces an Evolution entry for every concept, even stable ones.
- **SC-004**: All existing concepts (without relationship fields) continue to work without modification after this feature ships.
- **SC-005**: The contradiction-to-concept pathway is offered at least once when a contradiction exists, and the user can accept or reject it without disrupting the normal distill flow.

## Clarifications

### Session 2026-06-26

- Q: What is the exact frontmatter format for the `tensions` field? → A: A YAML list of objects, each with `concept` (name slug) and `boundary` (one-line description of the conflict context). Example: `tensions: [{concept: respect-user-state, boundary: "destructive actions inside automated pipelines"}]`
- Q: How does distill detect that one concept specializes another? → A: Two heuristics: (1) explicit prose mentions in the Related Concepts section ("a specialization of X"), and (2) membership overlap where one concept's members are a subset pattern of another's. Both evaluated by the LLM during Phase 2.
- Q: Should hierarchy links be proposed interactively or applied automatically? → A: Proposed interactively during distill. The user confirms or rejects each proposed relationship.

## Assumptions

- The current 5 concepts are small enough that hierarchy and tension detection can be done by the LLM reading all concept files in a single pass. No algorithmic pre-filtering is needed.
- Concept relationships are detected during distillation (batch process), not in real-time during sessions. This matches the existing distill model.
- The `tensions` field stores a descriptive boundary, not a numeric weight. Tension strength is left to Claude's judgment at recall time.
- Evolution tracking is append-only within the concept file's Evolution section. No separate changelog file is needed at the current corpus size.
- Circular hierarchy detection is limited to direct cycles (A specializes B, B specializes A). Longer transitive cycles are unlikely at the current concept count and can be deferred.
