---
name: memory:lint
version: 0.1.0
description: |
  Semantic health check across all CC memories. Detects contradictions,
  orphans, and gaps that automated staleness detection cannot catch.
allowed-tools:
  - Bash
  - Read
  - Glob
  - Grep
---

# Memory Lint

Run a semantic health check across all Claude Code memories. Surfaces contradictions, orphans, and gaps that automated staleness detection cannot catch.

## Execution Steps

1. **Scan all memory files** across `~/.claude/projects/*/memory/*.md`. Exclude `MEMORY.md` index files.

2. **Filter by lifecycle status**: Read each file's frontmatter `status` field.
   - **Include**: `active` memories and `questioned` memories (no status field = `active`)
   - **Skip**: `retired` and `revised` memories

3. **Read each included memory's frontmatter and body content.** Track the total count and project count for the report header.

4. **Analyze for three finding types:**

   **Contradictions**: Two memories making opposing or conflicting claims about the same subject. This includes memories from different projects that give contradictory guidance (e.g., "prefer bundled PRs" in one project vs "always split into small PRs" in another). For each contradiction:
   - Link both memory files (project/filename)
   - Describe the specific contradiction
   - Suggest resolution: scope (clarify each memory's applicability), retire (one is outdated), or merge (combine into a single memory)
   - Recommend flagging the less-certain memory as `status: questioned` with `questioned-reason: contradiction`

   **Orphans**: Memories that have no `[[wikilink]]` references to other memories AND are not referenced by any other memory's `[[wikilink]]`. Completely isolated in the memory graph. For each orphan:
   - Link the memory file
   - Explain why it appears isolated
   - Suggest: connect (add relevant links), verify (confirm it's still needed), or retire

   **Gaps**: Topics or subjects mentioned across multiple memories that lack a dedicated consolidating memory. For example, if "Kubernetes" is referenced in 4 different project memories but no memory captures the user's overall Kubernetes approach. For each gap:
   - Name the topic
   - List the memories that reference it
   - Suggest creating a consolidating memory

5. **Format the report:**

   ```markdown
   # Memory Lint Report

   **Scanned**: {count} memories across {project_count} projects
   **Filtered**: active and questioned only (skipped retired/revised)

   ## Contradictions

   {findings or "None found."}

   ## Orphans

   {findings or "None found."}

   ## Gaps

   {findings or "None found."}

   ## Summary

   {count of findings by type, or "No issues found. All memories are healthy."}
   ```

6. **Present the report** directly in the session. Do not write the report to a file.

## Rules

- Present recommendations for lifecycle changes (e.g., flagging as `questioned`), but do NOT modify any memory files without explicit user confirmation.
- When modifying memory files in other projects' directories, use `sed` or `awk` via Bash instead of the Write/Edit tools. CC restricts Write/Edit to the current project scope, but memory files live across all project directories under `~/.claude/projects/`.
- The report reads from `~/.claude/projects/*/memory/` (the authoritative CC source), not from the synced Obsidian copies.
- After any memory files have been modified (fixes applied, status changed), run the sync script to update the Obsidian copies immediately.
- If no memory directories or files are found, report: "No memories found across any projects."
