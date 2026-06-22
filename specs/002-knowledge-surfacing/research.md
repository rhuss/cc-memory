# Research: Knowledge Surfacing in Sessions

**Date**: 2026-06-20

## R1: MEMORY.md Section Replacement Strategy

**Decision**: Use sed to delete from `## Knowledge` heading to end of file, then append new content.

**Rationale**: MEMORY.md has a simple structure (index entries followed by optional sections). The knowledge section always goes at the end. Deleting from the heading to EOF and appending is simpler and more reliable than trying to find the end of the section (which could be followed by other content in theory but never is in practice).

**Alternatives considered**:
- Marker-based replacement (`<!-- KNOWLEDGE START -->` / `<!-- KNOWLEDGE END -->`): More precise but adds invisible markers that could confuse users editing MEMORY.md manually.
- Full file regeneration: Would require understanding the full MEMORY.md format, which is managed by CC's auto-memory system and should not be touched beyond the Knowledge section.

## R2: Concept Membership Parsing

**Decision**: Parse the `## Membership` section of concept files, extracting project names from the `project/filename` format in each bullet point.

**Rationale**: Concept files use the format `- \`project/filename.md\` — description` under Core, Related, and Peripheral subsections. The project name is the part before the `/`. This matches the short names produced by `extract_project_name()`.

**Pattern**: `grep -oP '`[^/]+' concepts/*.md | sed 's/`//'` extracts project short names from membership lines. On macOS (no -P): use `sed -n 's/.*`\([^/]*\)\/.*/\1/p'`.

## R3: Insight Source-Projects Parsing

**Decision**: Parse `source-projects` from insight file frontmatter using the existing `parse_frontmatter_field` function pattern.

**Rationale**: Insight files have `source-projects: [project-a, project-b]` in YAML frontmatter. The sync script already has frontmatter parsing functions. The list format needs bracket/comma stripping.

## R4: Performance of Scanning All Knowledge Files

**Decision**: Sequential scan is sufficient. No caching needed.

**Rationale**: Expected corpus is 5-50 concept files and 5-20 insight files. Each file needs only frontmatter + membership section parsed (not full body). At ~1ms per file read + parse, total scan time is well under 100ms. Adding a cache (e.g., a manifest file) would add complexity without measurable benefit at this scale.

**Revisit when**: Corpus exceeds 200 knowledge files or scan time exceeds 500ms.

## R5: Handling Projects with No MEMORY.md

**Decision**: Create MEMORY.md with just the `## Knowledge` section if it doesn't exist.

**Rationale**: Some project directories may not have a MEMORY.md yet (new projects, or projects where CC hasn't created any memories). Creating a minimal MEMORY.md with only the Knowledge section is safe because CC will add its own entries above the section as memories are created. The Knowledge section at the end doesn't interfere with CC's memory index management.
