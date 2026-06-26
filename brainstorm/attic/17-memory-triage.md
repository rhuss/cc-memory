# Brainstorm: Memory Triage Command

**Date:** 2026-06-22
**Status:** spec-created (spec 003-memory-triage)

## Problem Framing

The staleness detection hook marks memories as `questioned` when they exceed an age threshold. These accumulate in the Obsidian "Memories Needing Review" Base view, but there's no fast way to work through the queue. Currently, the only options are manual file editing or running a full `/memory:distill` (which is heavyweight and primarily focused on consolidation/concept formation, not triage).

The user wants an inbox-zero workflow: see the list, make quick decisions (keep or delete), get to zero, move on.

A related decision made during this session: the `retired` and `revised` lifecycle statuses were dropped in favor of physical deletion. Dead memories create noise and their status is easy to overlook. The Obsidian sync preserves historical copies. This simplification makes triage cleaner: the only actions are "revalidate" or "delete."

## Approaches Considered

### A: Smart auto-resolve + interactive triage (chosen)

Two-pass processing:

**Pass 1 (automatic):** Auto-revalidate perpetual feedback memories. These are type `feedback` memories whose content is timeless behavioral guidance (writing style rules, process discipline, tool usage patterns). They don't expire by age; the guidance is permanent until the user explicitly says otherwise. Set them back to `active` and update `last-validated`. Report what was auto-resolved.

**Pass 2 (interactive):** Present remaining questioned memories one at a time. For each, show name, project, description, questioned-reason, and a one-line body preview. User picks: keep (revalidate), delete (remove file), or show (expand full body before deciding).

After both passes: auto-run sync to update Obsidian.

- Pros: Fast (auto-resolves the bulk of age-questioned feedback memories), focused (only stops for things that need judgment), gets the queue to zero in one pass
- Cons: The "perpetual feedback" heuristic could misclassify a feedback memory about a specific tool version that IS time-sensitive. Needs a conservative heuristic.

### B: Pure interactive triage

Every questioned memory gets presented. No automatic decisions. Show all items in a numbered list first, then walk through each one.

- Pros: No risk of misclassifying. User sees everything.
- Cons: Slower. Most questioned memories from age staleness are perpetual feedback that don't genuinely need human review. Defeats the inbox-zero-fast goal.

## Decision

**Approach A: Smart auto-resolve + interactive triage.** The auto-resolution for perpetual feedback is what makes this practical. The heuristic should be conservative: only type `feedback` memories that don't reference specific versions, dates, or time-bound project state get auto-resolved. Anything borderline goes to interactive triage.

## Key Requirements

1. **New standalone command**: `/memory:triage` with its own skill file
2. **Two-pass processing**: auto-resolve pass first, then interactive pass
3. **Auto-resolution heuristic**: Type `feedback` + content is timeless behavioral guidance. Time-sensitive indicators (version numbers, specific dates, project-state references like "current sprint", "after the migration") should block auto-resolution.
4. **Interactive triage UI**: For each item show name, project, description, questioned-reason, one-line body preview. Actions: keep (revalidate), delete (rm file), show (expand full body)
5. **Auto-sync**: Run sync to Obsidian after triage completes
6. **Multiple questioned-reasons**: Support `age` (from staleness detector), `contradiction` (from lint), `orphan` (from lint). Triage handles all reasons in one queue.
7. **Lifecycle simplification**: No more `retired` or `revised` statuses. Invalid memories are deleted. Already implemented in this session.
8. **Report**: Show summary of what was auto-resolved and what was manually triaged

## Open Questions

- Exact heuristic for "perpetual feedback" classification: keyword blocklist for time-sensitive indicators, or type-based with exceptions?
- Should `/memory:lint` automatically set `questioned` status with `contradiction`/`orphan` reasons, or just report findings for manual action? (Currently lint reports but doesn't modify files.)
- Should triage support a `--project` filter to triage only one project's memories?
