# Tasks: Concept Relationships and Evolution

**Input**: Design documents from `specs/005-concept-relationships/`
**Prerequisites**: plan.md, spec.md

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)

## Phase 1: Foundational (Concept File Format)

**Purpose**: Define the new frontmatter fields in the distill skill so concepts can carry relationship data

- [x] T001 Add `specializes`, `generalizes`, and `tensions` field definitions to the concept file format documentation in Step 2.1 of `memory/skills/distill/SKILL.md`, specifying that these are optional YAML list fields written during concept creation/update

---

## Phase 2: User Story 1 - Concept Hierarchy Links (Priority: P1)

**Goal**: Distill detects and formalizes specialization/generalization relationships between concepts

**Independent Test**: After running distill, the concept "search-before-create" should have `specializes: [verify-before-act]` in its frontmatter

- [x] T002 [US1] Add Step 2.2 "Relationship Detection" to Phase 2 of `memory/skills/distill/SKILL.md` that instructs Claude to compare each pair of concepts for hierarchy signals: explicit prose mentions in Related Concepts section, pattern subsumption, and membership overlap
- [x] T003 [US1] Add interactive proposal instructions to Step 2.2 in `memory/skills/distill/SKILL.md`: for each detected hierarchy, present the relationship to the user with evidence (which signals triggered it), and on acceptance write `specializes`/`generalizes` to both concept files' frontmatter
- [x] T004 [US1] Add circular hierarchy rejection logic to Step 2.2 in `memory/skills/distill/SKILL.md`: before accepting a hierarchy link, verify that accepting it would not create A specializes B and B specializes A

---

## Phase 3: User Story 2 - Tension Edges (Priority: P2)

**Goal**: Distill identifies and records when two concepts can conflict in the same context

**Independent Test**: After distill, concepts "pipeline-discipline" and "respect-user-state" should have tension entries describing the destructive-action-in-pipeline conflict

- [x] T005 [US2] Add Step 2.3 "Tension Detection" to Phase 2 of `memory/skills/distill/SKILL.md` that instructs Claude to identify concept pairs sharing 2+ members whose patterns can conflict, and propose a boundary description for each tension
- [x] T006 [US2] Add tension frontmatter writing instructions to Step 2.3 in `memory/skills/distill/SKILL.md`: on user acceptance, write `tensions` entries to both concept files with `concept` (name slug) and `boundary` (one-line conflict description)

---

## Phase 4: User Story 3 - Concept Evolution Tracking (Priority: P2)

**Goal**: Every distillation run records membership and relationship changes in the Evolution section

**Independent Test**: After two distill runs, each concept's Evolution section should have two timestamped entries

- [x] T007 [US3] Modify the concept file writing instructions in Phase 2 of `memory/skills/distill/SKILL.md` to capture the concept's current membership count and relationships before making changes
- [x] T008 [US3] Add Evolution section update instructions to Phase 2 of `memory/skills/distill/SKILL.md`: after updating a concept, compute the delta (new members, lost members, new relationships, changed relationships) and append a timestamped entry to the Evolution section
- [x] T009 [US3] Add "Stable" entry instructions: when a concept has no membership or relationship changes during a distillation run, append a "YYYY-MM-DD: Stable (no changes)" entry rather than omitting

---

## Phase 5: User Story 4 - Contradiction as Creative Signal (Priority: P3)

**Goal**: When distill finds contradictions, it offers to create a reconciling concept before standard resolution

- [x] T010 [US4] Modify Step 1.5 (Contradiction Resolution) in Phase 1 of `memory/skills/distill/SKILL.md` to add a "reconciliation" option before the existing resolution options: ask the user "Could a higher-level concept reconcile both positions?" with a suggested concept name and pattern
- [x] T011 [US4] Add concept creation from contradiction instructions to Step 1.5 in `memory/skills/distill/SKILL.md`: on user acceptance of reconciliation, create a new concept file with both contradicting memories as core members, the reconciliation as the pattern, and proceed without resolving the contradiction (it's now captured in the concept)

---

## Phase 6: Sync Script Updates

**Purpose**: Parse new frontmatter fields and support hierarchy-aware knowledge surfacing

- [x] T012 [P] Update `transform_frontmatter()` in `memory/scripts/sync-memory-to-obsidian.sh` to read and pass through `specializes`, `generalizes`, and `tensions` fields from concept files during Obsidian sync
- [x] T013 [P] Update `refresh_all_knowledge_indexes()` in `memory/scripts/sync-memory-to-obsidian.sh` to implement hierarchy-aware relevance: if concept A is relevant to a project and A generalizes concept B, then B is also included in that project's Knowledge section

---

## Phase 7: Polish & Documentation

- [x] T014 [P] Update `README.md` with concept relationships documentation: hierarchy links, tension edges, evolution tracking, and contradiction-as-concept
- [x] T015 [P] Update the concept file format example in `README.md` to show the new frontmatter fields

---

## Dependencies

```
T001 (format) → T002-T004 (hierarchy), T005-T006 (tension), T007-T009 (evolution)
T002-T004 (US1: hierarchy) → T013 (hierarchy-aware surfacing)
T005-T006 (US2: tension) → independent after T001
T007-T009 (US3: evolution) → independent after T001
T010-T011 (US4: contradiction) → independent (modifies Phase 1, not Phase 2)
T012-T013 (sync) → after T001 (needs format defined)
T014-T015 (docs) → after all implementation tasks
```

## Implementation Strategy

**MVP**: Phase 1 + Phase 2 (T001-T004). Delivers hierarchy links. The most impactful relationship type since it enables inherited relevance in knowledge surfacing.

**Incremental delivery**:
1. T001-T004: Hierarchy links work (specializes/generalizes)
2. T005-T006: Tension edges work
3. T007-T009: Evolution tracking works
4. T010-T011: Contradiction-as-concept works
5. T012-T013: Sync script updates
6. T014-T015: Documentation
