# Brainstorm: CC Memory Plugin

**Date:** 2026-06-01
**Status:** spec-created (plugin implemented, specs 001-003)

## Problem Framing

The CC memory management system has grown organically across multiple specs and locations:

- **Spec 003** (memory sync): A bash SessionEnd hook at `~/.claude/hooks/sync-memory-to-obsidian.sh` that syncs CC memories to an Obsidian vault, transforms frontmatter, injects wikilinks, and generates a MOC.
- **Spec 004** (belief lifecycle): Status fields (`active`, `questioned`, `retired`, `revised`) in memory frontmatter, staleness detection in the sync hook, CLAUDE.md instructions for lifecycle awareness.
- **Spec 005** (wiki patterns): Two CC skills (`/file-insight`, `/memory-lint`) in `~/.claude/commands/`, instruction sections in `~/.claude/CLAUDE.md` for auto-detection and entity resolution.
- **Brainstorms 05-10** (EEM): Episodic-Experiential Memory concepts (derived beliefs, contradiction detection, expert views) explored but not yet consolidated.

This scattered implementation creates several problems: the global CLAUDE.md keeps growing with memory-related instructions, the sync hook is a monolithic bash script handling sync + staleness + MOC generation, skills live as loose files with no shared config, and the whole system is hardwired to Obsidian with no backend flexibility.

The goal is to consolidate everything into a single `cc-memory` plugin that owns the full memory knowledge layer as a parallel system alongside CC's built-in auto memory.

## Approaches Considered

### A: Plugin-as-Skills (chosen)

Package everything as a CC plugin (`~/.claude/plugins/cc-memory/`) with a backend abstraction layer and instruction-based EEM capabilities.

**Structure:**
- Backend interface: `MemoryBackend` with implementations for markdown (vanilla files in a directory) and Obsidian (wikilinks, frontmatter transformation, MOC generation).
- Skills: `/memory-sync`, `/memory-lint`, `/file-insight`, `/memory-derive` (EEM derivation within sessions), entity resolution instructions.
- Hooks: SessionEnd hook for automatic sync + staleness detection.
- Plugin config: Backend selection, paths, staleness thresholds.

- Pros: Stays within the CC skill/plugin system. No external services needed. Cleanly installable and removable. Backend swap is a config change. Global CLAUDE.md shrinks significantly.
- Cons: EEM derivation quality depends on per-session Claude analysis. No persistent belief store between sessions. No cross-session querying without re-reading files.

### B: Plugin + MCP Server

Same plugin for user-facing commands, plus a separate MCP server for the EEM pipeline with SQLite-backed belief storage and build/query model split.

- Pros: Real multi-level derivation with persistence. CC can query consolidated knowledge via MCP tools without re-reading all memories. Matches Ben's EEM architecture.
- Cons: Significantly more engineering. Running service dependency. Two systems to maintain.

### C: Plugin with Deferred EEM

Start with the plugin (Approach A), architect the backend interface so EEM can be added later as a third backend type.

- Pros: Ships useful consolidation quickly. EEM work is deferred but planned for architecturally.
- Cons: The abstraction might not fit EEM's needs if designed without it.

## Decision

**Approach A: Plugin-as-Skills**, with the backend interface designed to be extensible for a future EEM backend. The MCP server for persistent EEM is captured in a separate brainstorm (#13) for future iteration.

## Key Requirements

### Plugin structure
- Plugin root at `~/.claude/plugins/cc-memory/` (or equivalent CC plugin location)
- Plugin config file for backend selection, vault/directory paths, and feature toggles
- All memory-related CLAUDE.md instructions migrate into the plugin's system prompt injection
- SessionEnd hook migrates from `~/.claude/hooks/` into the plugin

### Backend abstraction
- Two backends shipping from day one: markdown (vanilla) and Obsidian
- Common interface: store memory, retrieve memory, generate index, search
- Markdown backend: writes plain `.md` files to a configured directory, generates a flat `INDEX.md`
- Obsidian backend: current sync hook behavior (frontmatter transformation, wikilink injection, MOC generation)
- Backend selected via plugin config, not hardcoded

### Consolidated features (migrated from specs 003-005)
- **Memory sync**: Automatic SessionEnd sync from CC memory dirs to the configured backend
- **Belief lifecycle**: Staleness detection, status transitions, age-based and project-inactivity flagging
- **Insights**: `/file-insight` skill for cross-project analysis capture, auto-detection instructions
- **Memory lint**: `/memory-lint` skill for corpus health checking (contradictions, orphans, gaps)
- **Entity resolution**: Search-first behavior before creating new memories (two-phase hybrid search)
- **MOC/index generation**: Backend-specific index format (MOC with wikilinks for Obsidian, INDEX.md for markdown)

### EEM concepts (instruction-based, within sessions)
- `/memory-derive`: Instruct Claude to perform single-pass derivation across memories, surfacing cross-project patterns
- Contradiction detection integrated into `/memory-lint` (already done in spec 005)
- Expert views deferred (parked, revisit when EEM matures)

### Migration path
- Spec 003 sync hook functionality moves into the plugin
- Spec 004 lifecycle instructions move from CLAUDE.md to plugin system prompt
- Spec 005 skills move from `~/.claude/commands/` to plugin skills directory
- Spec 005 CLAUDE.md sections (insight detection, entity resolution) move to plugin system prompt
- Old files can be removed once the plugin is installed and validated

## Implementation Status

**Installed:** Plugin is installed at user scope (`memory@memory-plugin-development`) with commands, skills, scripts, and a SessionEnd sync hook.

### What migrated successfully
- SessionEnd sync hook (runs from plugin install path)
- Skills: `/memory:sync`, `/memory:lint`, `/memory:insight`, `/memory:dream`
- Plugin config (`knowledge/config.yaml`)

### What cannot migrate: passive behavioral instructions

CC plugins (as of June 2026) have **no instruction injection mechanism**. The `plugin.json` schema supports `name`, `version`, `description`, `author`, `license`, `hooks` but has no `instructions`, `systemPrompt`, or equivalent field. A CLAUDE.md at the plugin root is only loaded when working *on* the plugin repo, not injected into consumer sessions.

Three sections in `~/.claude/CLAUDE.md` provide passive behavioral rules that shape how Claude acts in every session without explicit invocation:

- **Memory Lifecycle Awareness**: Instructs Claude to respect `status` fields (`active`, `questioned`, `retired`, `revised`) when reading any memory file
- **Cross-Project Insights Auto-Detection**: Trigger condition evaluated on every response, offering to save analysis when 2+ project directories are referenced
- **Entity Resolution for Memories**: Modifies Claude's default memory-creation behavior to search-first before creating

These **must remain in `~/.claude/CLAUDE.md`** until CC plugins gain an instruction injection capability. The original migration plan assumed this capability existed.

### Cleanup completed from previous setup
- Old SessionEnd hook entry removed from `~/.claude/settings.json` (duplicate of plugin hook)
- Old hook script at `~/.claude/hooks/sync-memory-to-obsidian.sh` removed
- Old commands at `~/.claude/commands/file-insight.md` and `~/.claude/commands/memory-lint.md` removed (replaced by plugin skills)

## Open Questions

- Should the markdown backend support wikilink-style cross-references (double brackets) or stick to standard markdown links?
- How should the plugin config handle multiple backends simultaneously (e.g., sync to both markdown and Obsidian)?
- What happens to existing synced memories when switching backends? Migration tool needed?
- When CC plugins gain an instruction injection mechanism, migrate the three CLAUDE.md sections into the plugin and remove them from `~/.claude/CLAUDE.md`
