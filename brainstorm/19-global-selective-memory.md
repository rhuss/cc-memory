# Brainstorm: Global Selective Memory

**Date:** 2026-07-02
**Status:** active

## Problem Framing

cc-memory's per-project memories work well within a project, and concepts bridge knowledge across projects. But there is no global memory layer that makes cross-project knowledge available without loading everything into context.

The global `~/.claude/CLAUDE.md` serves as a manual global memory, but it is all-or-nothing: every line gets loaded every session, burning context tokens whether relevant or not. After months of use, it grows large with preferences, conventions, and project references that are only relevant to specific types of work.

The core need: **selective global memory that activates based on what you are doing, not where you started the session.** When writing a blog post, Claude should know your writing preferences without loading your Kubernetes deployment notes. When debugging, the reverse.

This is the same problem that context-aware surfacing (spec 006) solves at the project level. The question is whether the same mechanism (knowledge entries with context hints) can work at the global level.

### Use Cases

- Starting a session in any directory and Claude already knows where your projects live, what tech stacks they use, and how to navigate between them
- Claude remembering your workspace layout (source directories, build commands, key artifacts) without explicit instructions
- Preferences that span all projects (writing style, tool preferences, git conventions) being available selectively rather than always loaded
- Reducing the manual maintenance burden on CLAUDE.md

## Approaches Considered

### A: Global Knowledge Index with Context Hints (chosen)

Add a `## Knowledge` section to the global `~/.claude/MEMORY.md` (the global auto-memory index) that works like project-level knowledge but draws from cross-project memories and concepts. The sync hook already builds knowledge indexes per project. Extend it to build a global index too, with context hints.

Instead of 200 lines of preferences in CLAUDE.md, you'd have 10-15 one-line knowledge entries with `(when: ...)` hints. Claude reads the hints, decides which to load, and reads the full file only when relevant.

- Pro: Builds on existing infrastructure (context hints, activation tracking)
- Pro: Selective by design, uses the mechanism from spec 006
- Con: Still limited by what Claude decides is relevant from a one-line hint
- Con: Requires the global MEMORY.md to have the Knowledge section

### B: Workspace Map File

Auto-generated `~/.claude/workspace.md` from scanning all project directories. Compact map of project name, path, tech stack, key commands, last active date.

- Pro: Solves the "where is this project" problem directly
- Pro: Auto-maintained
- Con: Still loaded every session (not selective)
- Con: Only covers workspace navigation, not preferences or behavioral memory

### C: Tiered Memory Architecture

Three tiers: (1) always-loaded (tiny, <20 lines), (2) index-loaded (knowledge entries with hints), (3) on-demand (full files, read only when referenced). Distill promotes frequently-used project memories to the global index tier.

- Pro: Most complete solution, truly selective
- Pro: Activation data drives promotion
- Con: More complex to implement
- Con: The "index" tier is essentially Approach A

## Decision

**Approach A as the starting point, with C as the long-term vision.** A is implementable with what we have (spec 006 context hints, sync hook knowledge indexes). It gives us something concrete to evaluate. The tiered architecture (C) is the natural evolution once global knowledge entries are working.

## Key Requirements

- Global knowledge index written to `~/.claude/MEMORY.md` by the sync hook
- Entries include context hints from concept/insight `contexts` fields
- Concepts with high activation across many projects are auto-promoted to the global index
- Global index is compact (target: <20 entries)
- Claude reads the full concept/insight file only when the context hint matches the current task
- No manual maintenance required (the index rebuilds on every sync)

## What This Does NOT Include

- Replacing CLAUDE.md (it keeps its role for explicit rules and instructions)
- Embedding-based retrieval or vector search
- MCP server or infrastructure changes
- Automatic migration of existing CLAUDE.md content into memories

## Open Questions

- Should the global index include project-specific memories promoted by activation, or only concepts and insights?
- How to handle the chicken-and-egg: the global MEMORY.md needs to exist before any project session starts, but the sync hook runs at session end. First-run bootstrapping?
- What is the right cap for global knowledge entries? Too many defeats the purpose.
- Should workspace navigation (project locations, tech stacks) be a separate mechanism (Approach B) or folded into global knowledge?

## Relationship to Prior Work

| Prior Spec | Relationship |
|---|---|
| 002 Knowledge Surfacing | This extends knowledge surfacing from project-level to global-level |
| 004 Activation Provenance | Activation data drives which memories get promoted to global index |
| 006 Context-Aware Surfacing | Context hints are the filtering mechanism for global entries |
