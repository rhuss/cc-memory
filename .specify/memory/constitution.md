<!--
Sync Impact Report:
- Version change: 0.0.0 → 1.0.0 (initial ratification, all principles new)
- Added principles: Spec-First, Lifecycle Governance, Non-Destructive Operations, Documentation Currency
- Added sections: Quality Standards, Development Workflow
- Templates requiring updates: ⚠ none checked (initial constitution)
- Follow-up TODOs: none
-->

# cc-memory Constitution

## Core Principles

### I. Spec-First Development

Every feature MUST begin with a specification before implementation starts.
The spec defines acceptance scenarios with Given/When/Then format.
Implementation follows the spec; deviations trigger spec evolution
(`/speckit-spex-evolve`), not silent drift.

### II. Lifecycle Governance

Every memory and concept carries a `status` field governed by a finite
state machine: `active → questioned → revised | retired`. Transitions
MUST follow valid paths. No memory is deleted; superseded memories are
marked `revised` with a `superseded-by` reference. Concepts below the
viability threshold (2 sources from 2 projects) are flagged, not removed.

### III. Non-Destructive Operations

All corpus operations (distill, lint, sync) MUST preserve data integrity.
Duplicates are merged, not deleted. Contradictions require user input;
auto-resolution is prohibited. Verbose entries are compressed while
preserving essential meaning. File modifications to memories outside the
current project scope MUST use shell commands (`sed`/`awk`), not
Write/Edit tools.

### IV. Documentation Currency

Documentation MUST be updated for every feature. The README, command
reference, and usage examples MUST reflect the current state of the
plugin after each change. New commands require a usage example in the
README showing both basic invocation and common options. Changed behavior
MUST update existing examples, not leave stale documentation for users
to discover.

## Quality Standards

- Skills MUST define allowed-tools in frontmatter
- Shell scripts MUST use `set -euo pipefail`
- Config values MUST be overridable via environment variables
- Sync operations MUST be idempotent and use atomic locking
- Frontmatter modifications MUST preserve existing fields not being changed

## Development Workflow

- Smoke tests validate acceptance scenarios interactively before merge
- The sync script runs as a SessionEnd hook; changes MUST NOT break
  non-interactive execution
- Plugin reinstall (`make reinstall`) MUST be idempotent
- Bug fixes found during smoke testing are fixed inline and committed
  with the feature

## Governance

This constitution governs all development on the cc-memory plugin.
Amendments require updating this file, bumping the version, and verifying
consistency with dependent templates via the propagation checklist.

Amendment procedure:
1. Propose the change via `/speckit-constitution`
2. Review the Sync Impact Report
3. Commit with message referencing the version bump

Versioning follows semver: MAJOR for principle removals or redefinitions,
MINOR for new principles or material expansions, PATCH for clarifications.

**Version**: 1.0.0 | **Ratified**: 2026-06-20 | **Last Amended**: 2026-06-20
