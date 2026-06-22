# Tasks: Memory Triage Command

**Feature**: Memory Triage Command
**Branch**: `003-memory-triage`
**Generated**: 2026-06-22

## Phase 1: Setup

- [ ] T001 Create command file at memory/commands/triage.md with description, argument-hint, and skill invocation

## Phase 2: Foundational

- [ ] T002 Create skill file at memory/skills/triage/SKILL.md with frontmatter (name, version, description, allowed-tools: Bash, Read, AskUserQuestion)

## Phase 3: Core Triage Flow (US1 - Triage to Zero)

**Goal**: User runs `/memory:triage`, all questioned memories are processed, queue reaches zero.
**Independent Test**: Run with a mix of questioned feedback and project memories. Verify auto-resolve and interactive passes both work.

- [ ] T003 [US1] Add Step 1 to SKILL.md: Scan corpus - find all `~/.claude/projects/*/memory/*.md` files with `status: questioned` in frontmatter, extract name, description, type, questioned-reason, project name from path, and file path
- [ ] T004 [US1] Add Step 2 to SKILL.md: Auto-resolution pass - classify each questioned memory by type (check top-level `type:` then `metadata.type:`), for type `feedback` check body for time-sensitive indicators (version patterns, year patterns, temporal phrases per data-model.md), auto-revalidate perpetual feedback using sed to set status to active and update last-validated
- [ ] T005 [US1] Add Step 3 to SKILL.md: Interactive triage pass - for each remaining memory, present via AskUserQuestion with name, project, description, questioned-reason, one-line preview; offer Keep/Delete/Show options; group by project
- [ ] T006 [US1] Add Step 4 to SKILL.md: Apply actions - for "keep" use sed to set status active and update last-validated and remove questioned-reason; for "delete" use rm to remove the file; handle platform detection for sed -i syntax (macOS vs Linux)
- [ ] T007 [US1] Add Step 5 to SKILL.md: Auto-sync - locate sync script via find, invoke it after all items are processed

## Phase 4: Inspect Before Deciding (US2)

**Goal**: User can see full memory content before making keep/delete decision.
**Independent Test**: Select "Show" during triage, verify body displays, then keep or delete.

- [ ] T008 [US2] Add "Show" action handling to Step 3 in SKILL.md: when user selects "Show full content", read and display the full memory body, then re-prompt with only Keep/Delete options

## Phase 5: Triage Report (US3)

**Goal**: Summary report with counts of auto-resolved, kept, deleted, remaining.
**Independent Test**: Run triage, verify report counts match actions taken.

- [ ] T009 [US3] Add Step 6 to SKILL.md: Generate and display summary report with counts (auto-resolved, kept, deleted, skipped, remaining) and per-project breakdown

## Phase 6: Polish & Edge Cases

- [ ] T010 Add edge case handling: empty queue message ("No questioned memories found. Inbox zero!"), early exit on "done", missing sync script warning, files deleted between scan and action
- [ ] T011 Update README.md to add `/memory:triage` to the command table with usage example
- [ ] T012 Update CLAUDE.md to add `/memory:triage` to the commands table

## Dependencies

```
T001 → T002 → T003 → T004 → T005 → T006 → T007
                                 └→ T008
                       T007 → T009
                       T009 → T010 → T011, T012
```

## Parallel Opportunities

- T011 and T012 can run in parallel (different files, no dependencies on each other)

## Implementation Strategy

**MVP**: Phases 1-3 (T001-T007) deliver the core triage flow with auto-resolve and interactive passes. This alone gets the queue to zero.

**Incremental**: Phase 4 (T008) adds inspect-before-decide. Phase 5 (T009) adds the report. Phase 6 (T010-T012) handles polish and docs.
