# cc-memory

Claude Code plugin for memory knowledge management. Consolidates memory sync,
semantic linting, cross-project insights, and lifecycle governance into a
single installable plugin.

## Features

- **Sync** (`/memory:sync`): Sync CC memories to Obsidian vault with frontmatter
  transformation, wikilink injection, and MOC generation
- **Lint** (`/memory:lint`): Semantic health check for contradictions, orphans, and gaps
- **Insight** (`/memory:insight`): File cross-project analysis as persistent vault notes
- **Dream** (`/memory:dream`): Memory consolidation (planned)

## Installation

```bash
make install
```

This installs the plugin and registers the SessionEnd hook for automatic sync.

After installation, remove these sections from `~/.claude/CLAUDE.md` (they are now
provided by the plugin's auto-injected instructions):
- Memory Lifecycle Awareness
- Cross-Project Insights
- Entity Resolution for Memories

## Verification

```bash
make check-hook   # Verify SessionEnd hook is registered
make validate     # Validate plugin manifests
```

## Development

```bash
make reinstall    # Full reinstall
make uninstall    # Remove plugin
```

## Background

This plugin consolidates work from:
- Spec 003 (memory sync): SessionEnd hook for Obsidian vault sync
- Spec 004 (belief lifecycle): Status fields, staleness detection, lifecycle awareness
- Spec 005 (memory wiki patterns): Insights, lint, entity resolution
- Brainstorm 12 (cc-memory plugin): Architecture decision for plugin consolidation
