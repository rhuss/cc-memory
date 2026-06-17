---
name: memory:insight
version: 0.1.0
description: |
  Capture cross-project analysis or synthesis as a persistent note in the
  Obsidian vault. Saves valuable analysis before it vanishes with the session.
allowed-tools:
  - Bash
  - Read
  - Write
  - Glob
  - Grep
---

# File Insight

Capture the most recent cross-project analysis or synthesis from this session as a persistent note in the Obsidian vault.

## When to Use

Invoke `/memory:insight` when you have produced substantial analysis that connects ideas, compares approaches, or synthesizes knowledge from multiple projects or domains. This saves the analysis before it vanishes with the session.

## Execution Steps

1. **Identify the most recent substantial output** in this session. Look for the last response that contains analysis, comparison, synthesis, or structured findings. If no substantial output exists, inform the user: "No substantial analysis found in this session to file as an insight."

2. **Generate the insight note** with the following structure:

   **Frontmatter** (YAML between `---` markers):
   ```yaml
   ---
   name: {kebab-case-slug}
   description: {one-line summary of the insight}
   type: insight
   source-projects:
     - {project-name-1}
     - {project-name-2}
   created-date: {YYYY-MM-DD}
   tags:
     - claude-memory
     - insight
   ---
   ```

   **Body** (three mandatory sections):
   ```markdown
   ## Key Findings

   - Finding 1
   - Finding 2
   - Finding 3
   (3-5 bullet points summarizing the core insight)

   ## Source Projects

   - **{project-a}**: How this project contributed to the analysis
   - **{project-b}**: How this project contributed to the analysis

   ## Trigger

   The original prompt or question that produced this analysis.
   ```

3. **Determine the filename**: `insight-{name}.md` where `{name}` is the frontmatter `name` field (already kebab-case).

4. **Create the insights directory** if it does not exist:
   ```bash
   mkdir -p ~/Obsidian/ro14nd/Claude-Memory/insights
   ```

5. **Check for filename collision** and write the note:
   ```bash
   target=~/Obsidian/ro14nd/Claude-Memory/insights/insight-{name}.md
   if [[ -f "$target" ]]; then
     n=2; while [[ -f "${target%.md}-${n}.md" ]]; do ((n++)); done
     target="${target%.md}-${n}.md"
   fi
   ```
   Write the note to the resolved `$target` path.

6. **Confirm to the user** what was filed and where. Include the file path and a brief summary of the insight.

## Rules

- The `source-projects` field should list the CC project directory names that contributed knowledge to the analysis. If the analysis draws on general knowledge rather than project-specific memories, use the current project name.
- The `name` slug should be descriptive and unique. Use lowercase with hyphens.
- Do not overwrite an existing insight file. If a file with the same name exists, append a numeric suffix.
- This skill works from any project directory. The output always goes to `~/Obsidian/ro14nd/Claude-Memory/insights/`.
