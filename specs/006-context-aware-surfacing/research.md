# Research: Context-Aware Knowledge Surfacing

**Date**: 2026-06-28

## Activity Type Detection

**Decision**: Use skill invocations as the primary signal for activity type detection. Map skill names to activity types via a configurable lookup table in config.yaml.

**Rationale**: Skill invocations are the most reliable signal available during a session. Each skill name carries semantic meaning about the activity (e.g., `blog:write` = writing, `systematic-debugging` = debugging). The sync hook already runs at session end and has access to the project context.

**Alternatives considered**:
- File type analysis (which files were modified): Too noisy, many file types are ambiguous
- Transcript full-text analysis: Expensive, requires parsing large transcripts, prone to false positives
- User self-reporting: Adds friction, users forget or skip

## YAML List Parsing in Bash

**Decision**: Parse `contexts` as a simple YAML list using line-by-line pattern matching, consistent with existing concept membership parsing.

**Rationale**: The sync script already parses YAML lists from concept files (e.g., `specializes`, `generalizes`, membership sections). Using the same pattern (detect list start, match `- value` lines) is consistent and proven.

**Alternatives considered**:
- Using `yq` for YAML parsing: Adds a dependency not currently required by the sync script
- JSON intermediate format: Adds conversion overhead, the `contexts` field is a simple string list

## Context Tag Vocabulary

**Decision**: Fixed controlled vocabulary of 8 activity types, stored in config.yaml, extensible by users.

**Rationale**: A controlled vocabulary prevents tag proliferation and ensures consistency across projects. Eight types cover the common activity categories observed in the user's workflow. The config makes it extensible without code changes.

**Alternatives considered**:
- Open-ended tagging (any string): Leads to inconsistency (e.g., "debug" vs "debugging" vs "bug-fixing")
- Hierarchical tags (e.g., "coding/implementing", "coding/refactoring"): Over-engineering for the current scale

## Context Aggregation Strategy

**Decision**: Frequency-based union for concept-level aggregation. Keep tags appearing in ≥2 member memories, or all tags for small concepts (<3 members).

**Rationale**: Frequency filtering removes noise from one-off associations. The ≥2 threshold ensures a tag represents a real pattern, not a fluke. Small concepts get all tags because with few members, every data point matters.

**Alternatives considered**:
- Majority vote (tag must appear in >50% of members): Too aggressive for concepts with diverse membership
- Union of all tags: Would propagate noise from peripheral members
- Weighted by activation score: Adds complexity without clear benefit at current scale

## Knowledge Entry Format

**Decision**: Parenthetical format `(when: tag1, tag2)` appended after the description.

**Rationale**: Compact, human-readable, and parseable by the LLM. The `when:` prefix makes the purpose self-documenting. Alphabetical ordering ensures deterministic output. Cap of 5 tags keeps entries concise.

**Alternatives considered**:
- Separate line with indentation: Breaks the one-entry-per-line format that MEMORY.md uses
- Square bracket format `[tag1, tag2]`: Conflicts with markdown link syntax
- Frontmatter-style metadata: MEMORY.md is not a frontmatter file
