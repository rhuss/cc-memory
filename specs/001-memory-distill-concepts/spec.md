# Feature Specification: Memory Distillation and Concept Formation

**Feature Branch**: `001-memory-distill-concepts`
**Created**: 2026-06-17
**Status**: Draft
**Input**: Evolve cc-memory with a `/memory:distill` command that performs two-phase consolidation and Hofstadter-inspired concept formation, with concepts as a new artifact type.
**Brainstorm**: [#13 - Distillation and Concepts](../../brainstorm/13-distillation-and-concepts.md)

## User Scenarios & Testing

### User Story 1 - Run Distillation to Clean Up Memory Corpus (Priority: P1)

A developer has accumulated 40+ memories across 6 projects over several months. Many are redundant (same pattern documented in slightly different words), some contradict each other (e.g., one says "use mocks" and another says "never use mocks" from different project contexts), and several are verbose where a single sentence would suffice. The developer runs `/memory:distill` to consolidate the corpus.

**Why this priority**: Consolidation is the prerequisite for meaningful distillation. A noisy corpus produces noisy concepts. This story delivers immediate standalone value even without concept formation.

**Independent Test**: Run `/memory:distill` on a corpus with known duplicates, contradictions, and verbose entries. Verify the source memory files are updated and the corpus is smaller and cleaner.

**Acceptance Scenarios**:

1. **Given** a memory corpus with two memories that describe the same pattern in different words, **When** the user runs `/memory:distill`, **Then** the redundant memory is merged into the canonical one, preserving the richer description, and the duplicate is removed or marked as revised with a superseded-by reference.
2. **Given** a memory corpus with two memories that contradict each other, **When** the user runs `/memory:distill`, **Then** Claude presents the contradiction to the user with context from both memories and asks which should prevail (or whether both are valid in their respective project contexts).
3. **Given** a verbose memory that could be expressed in one or two sentences, **When** the user runs `/memory:distill`, **Then** the memory is compressed while preserving its essential meaning, and the `last-validated` date is updated.

---

### User Story 2 - Form Concepts from Cross-Project Patterns (Priority: P1)

After consolidation, the developer's corpus contains clean memories across 6 projects. Several projects share structural patterns (e.g., "always search before creating" appears in memory management, Kubernetes CRD design, and blog publishing workflows). The developer wants these patterns surfaced as named concepts.

**Why this priority**: Concept formation is the core differentiating feature. Without it, distillation is just a better lint. Concepts provide the Hofstadter-inspired analogical reasoning layer that makes the memory system genuinely intelligent.

**Independent Test**: Run `/memory:distill` on a corpus with known cross-project patterns. Verify concept files are created in the concepts directory with correct structure, source attribution, and relationship annotations.

**Acceptance Scenarios**:

1. **Given** a consolidated corpus where 3+ memories across 2+ projects describe the same structural pattern, **When** distillation runs, **Then** a concept file is created in `Claude-Memory/concepts/` with a name, description of the analogical pattern, and references to the source memories.
2. **Given** a newly formed concept that shares structural similarities with an existing concept, **When** distillation runs, **Then** the new concept file includes a related-concepts section with wikilinks to the similar concept, annotated with the contexts in which the relationship holds.
3. **Given** a concept with source memories of varying relevance, **When** distillation runs, **Then** the concept file lists source memories ranked by qualitative distance: core (directly exemplify the pattern), related (share the pattern with variations), and peripheral (share surface-level similarities only).

---

### User Story 3 - Evolve Existing Concepts Across Runs (Priority: P2)

The developer runs `/memory:distill` a month after the first run. New memories have been added. Some reinforce existing concepts (more examples of the same pattern). Others weaken a concept (the pattern no longer holds in a project that changed direction). The developer expects concepts to evolve.

**Why this priority**: Concepts that don't evolve are just static labels. Evolution is what makes the system a living knowledge layer rather than a one-time analysis.

**Independent Test**: Run `/memory:distill` twice with corpus changes between runs. Verify that concept files reflect the changes: membership lists updated, confidence adjusted, evolution history recorded.

**Acceptance Scenarios**:

1. **Given** an existing concept and new memories that exemplify the same pattern, **When** distillation runs, **Then** the concept's membership list is updated to include the new memories, and an evolution entry records the strengthening.
2. **Given** an existing concept where source memories have been retired or revised, **When** distillation runs, **Then** the concept's membership list is updated to remove the invalid sources, and if the concept falls below a minimum threshold of supporting memories, it is flagged for review.
3. **Given** two existing concepts that have converged (their membership now largely overlaps), **When** distillation runs, **Then** Claude suggests merging the concepts and presents the merge to the user for approval.

---

### User Story 4 - Receive Distillation Suggestion (Priority: P3)

The developer has been working across several projects for two weeks without running distillation. 20+ new memories have accumulated since the last run. At the start of the next Claude Code session (in any project), the developer sees a suggestion to run distillation.

**Why this priority**: Automatic suggestions prevent the corpus from growing stale. But the feature works fine without them (users can always run manually), so this is lower priority.

**Independent Test**: Simulate corpus growth past the threshold. Verify the suggestion line appears in `~/.claude/MEMORY.md`. Start a new session and verify Claude mentions the suggestion. Run distillation and verify the suggestion line is removed.

**Acceptance Scenarios**:

1. **Given** that 20+ memories have been created or modified since the last distillation, **When** the SessionEnd sync hook runs, **Then** a suggestion line is appended to `~/.claude/MEMORY.md` with the count and date.
2. **Given** a distillation suggestion exists in `~/.claude/MEMORY.md`, **When** the user runs `/memory:distill`, **Then** the suggestion line is removed after distillation completes and the `.last-distill` timestamp is updated.
3. **Given** a distillation suggestion already exists in `~/.claude/MEMORY.md`, **When** the SessionEnd hook runs again, **Then** the existing suggestion line is updated (not duplicated) with the current count.

---

### Edge Cases

- What happens when the corpus is too large for Claude's context window? Distillation should fail gracefully with a clear message suggesting the user run on a subset of projects or wait for the semantic memory layer (brainstorm #14).
- What happens when `/memory:distill` is run on an empty corpus? It should report "no memories to distill" and exit cleanly.
- What happens when contradictions involve memories from projects with different lifecycle statuses (one active, one questioned)? The active memory should take precedence unless the user overrides.
- What happens when a concept's name conflicts with an existing insight file? Concepts and insights live in separate directories, so name conflicts are permitted. The MOC distinguishes them by section.
- What happens when the user declines all merge/contradiction suggestions during distillation? The corpus remains unchanged for those items, and the distillation report notes what was skipped.

## Clarifications

### Session 2026-06-17

- Q: What frontmatter schema should concept files use? → A: Mirror existing memory/insight conventions with concept-specific additions (name, description, type, status, created, last-distilled, source-count, membership-count). Body sections for pattern, membership, relationships, evolution.
- Q: How should contradictions be presented during consolidation? → A: Sequentially, one at a time with full context from both memories. User resolves each before seeing the next.
- Q: Should concepts have lifecycle governance? → A: Same lifecycle as memories (active, questioned, retired, merged). Flagged concepts become questioned; if still unsupported after next distillation, they become retired.

## Requirements

### Functional Requirements

- **FR-001**: The `/memory:distill` command MUST perform consolidation as its first phase: identifying and resolving duplicates, contradictions, and verbose entries across all project memory directories.
- **FR-002**: The `/memory:distill` command MUST perform concept formation as its second phase: analyzing the consolidated corpus for structural patterns (analogies) that recur across 2+ projects.
- **FR-003**: Consolidation MUST present contradictions to the user sequentially, one at a time, with full context from both memories (including project attribution and body content). The user resolves each contradiction before the next is presented. Duplicates and compression may be applied automatically without user interaction.
- **FR-004**: Concept files MUST be written to the `concepts/` subdirectory within the configured output directory (as defined in the plugin's `knowledge/config.yaml`), as markdown files with structured frontmatter.
- **FR-005**: Each concept file MUST include: a name, a description of the analogical pattern, source memories with project attribution, related concepts as wikilinks with context annotations, and a membership list with qualitative distance labels (core, related, peripheral).
- **FR-006**: Concept relationships MUST be annotated with the contexts in which they are relevant (e.g., "strong when working on memory lifecycle, weak when working on Kubernetes").
- **FR-007**: Concept files MUST track evolution across distillation runs, recording when concepts are strengthened, weakened, or merged.
- **FR-008**: The SessionEnd sync hook MUST track corpus growth since the last distillation and append a suggestion line to `~/.claude/MEMORY.md` when the threshold is exceeded.
- **FR-009**: The suggestion line in `~/.claude/MEMORY.md` MUST be removed after a successful distillation run.
- **FR-010**: The `MOC-Claude-Memory.md` MUST be updated to include a "Concepts" section listing all concept files with their source project count and membership size.
- **FR-011**: The `/memory:lint` command MUST remain read-only and not perform consolidation or concept formation.
- **FR-012**: Distillation MUST respect memory lifecycle statuses: retired and revised memories are excluded from both consolidation and concept formation.
- **FR-013**: After distillation completes, the command MUST output a summary report listing: memories merged, memories compressed, contradictions resolved, contradictions skipped, concepts created, concepts updated, and concepts flagged for review.
- **FR-014**: A concept MUST have at least 2 supporting source memories to be viable. If a concept falls below this threshold during evolution, it MUST be flagged for review rather than silently removed.
- **FR-015**: Concepts MUST use the same lifecycle statuses as memories: `active`, `questioned`, `retired`, `merged`. A concept flagged for review transitions to `questioned`. If still unsupported (below viability threshold) after the next distillation run, it transitions to `retired`. Merged concepts transition to `merged` with a `superseded-by` reference to the target concept.

### Concept File Schema

Concept files follow the same frontmatter conventions as existing memory and insight files, with concept-specific additions:

**Frontmatter fields:**
- `name` (required): kebab-case slug identifying the concept
- `description` (required): one-line summary of the analogical pattern
- `type: concept` (required): distinguishes from memory and insight files
- `status` (required): `active`, `questioned`, `retired`, or `merged`
- `created` (required): date of first distillation that formed this concept (YYYY-MM-DD)
- `last-distilled` (required): date of most recent distillation that touched this concept (YYYY-MM-DD)
- `source-count` (required): number of source memories contributing to this concept
- `membership-count` (required): total members across all distance tiers

**Body sections:**
- `## Pattern`: prose description of the structural analogy
- `## Membership`: ranked list of source memories with project attribution and distance labels (core/related/peripheral)
- `## Related Concepts`: wikilinks to other concepts with context annotations
- `## Evolution`: append-only log of changes across distillation runs (date, action, details)

### Key Entities

- **Memory**: An existing CC memory file (markdown with frontmatter) in a project's memory directory. Has a name, type, description, status, and body content.
- **Concept**: A derived abstraction representing a structural pattern found across multiple memories. Has a name, analogical pattern description, source memories, related concepts, membership list, and evolution history. Lives in `Claude-Memory/concepts/`.
- **Membership**: The relationship between a memory and a concept. Qualified by distance: core (directly exemplifies), related (shares pattern with variation), peripheral (surface-level similarity only).
- **Relationship**: A connection between two concepts, annotated with contexts in which the relationship is relevant. Represented as wikilinks in concept files.

## Success Criteria

### Measurable Outcomes

- **SC-001**: After running `/memory:distill` on a corpus with known redundancies, the total memory count is reduced by at least 10% through merging and compression.
- **SC-002**: After running `/memory:distill` on a corpus with cross-project patterns, at least one concept file is produced for every pattern that spans 3+ memories across 2+ projects.
- **SC-003**: Concept files accurately identify the structural pattern with source attribution that a human reviewer would agree with in 80%+ of cases.
- **SC-004**: A second distillation run on an evolved corpus correctly updates existing concepts (adding new members, removing invalid sources) rather than creating duplicates.
- **SC-005**: The distillation suggestion appears within one session after the corpus growth threshold is reached, and disappears after distillation runs.

## Assumptions

- The memory corpus fits within Claude's context window for a single distillation run. For corpora that exceed this limit, the feature gracefully degrades with a clear message (not a silent failure).
- The Obsidian vault path is configured via the plugin's `knowledge/config.yaml` and the vault directory exists.
- Concept files use the same frontmatter conventions as existing memory and insight files (YAML frontmatter between `---` delimiters).
- Users are comfortable reviewing and approving contradiction resolutions interactively during distillation.
- The qualitative distance labels (core, related, peripheral) provide sufficient granularity for the file-based approximation. Continuous distance metrics are deferred to the semantic memory layer (brainstorm #14).
- The SessionEnd hook already runs reliably. The distillation suggestion mechanism adds minimal overhead (one file stat comparison and at most one line write).
