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

Distill a **transferable principle** from cross-project analysis and persist it
as a note in the Obsidian vault. An insight is not a session summary. It is an
abstraction that would be useful in a context the author hasn't encountered yet.

## Gate Check (before writing anything)

Apply these three tests to the candidate insight. If it fails any, do NOT file
it. Tell the user why and suggest an alternative (project memory, commit
message, or just letting the session end).

1. **Transfer test**: State the principle in one sentence without naming any
   project, PR, tool, or person. If you can't, it's project documentation.
   - FAIL: "OpenShell uses imperative actions, not declarative state"
   - PASS: "Imperative action-based APIs resist declarative auth models;
     bridge layers are needed at integration boundaries"

2. **Novelty test**: Would a senior engineer in the relevant domain find this
   surprising or non-obvious? "Use mocks for faster iteration" fails.
   "Decouple idea capture from idea exploration in review pipelines" passes.

3. **Recurrence test**: Has this pattern appeared (or could it plausibly
   appear) in 2+ unrelated contexts? A finding that only applies to one
   specific system is a project memory, not an insight.

If borderline, err toward NOT filing. A small corpus of strong insights is
more useful than a large corpus with noise.

## Execution Steps

1. **Identify the candidate** from the current session. Look for analysis that
   connects ideas across projects or domains. If nothing qualifies, say so.

2. **Run the gate check** (above). If the candidate fails, inform the user
   with the specific test it failed and suggest the right home for the content.

3. **Distill the principle**. Write the insight at the level of abstraction
   where it transfers. Strip project-specific details down to examples that
   illustrate the principle, not define it.

4. **Generate the insight note**:

   **Frontmatter**:
   ```yaml
   ---
   name: {kebab-case-slug}
   description: {the transferable principle in one sentence}
   type: insight
   source-projects:
     - {project-name-1}
     - {project-name-2}
   created-date: {YYYY-MM-DD}
   tags: [claude-memory, insight]
   ---
   ```

   **Body** (three mandatory sections):

   `## Key Findings` (3-5 bullets). Each finding should be a *principle*, not
   a *fact about a project*. Lead with the generalization, then use the
   specific project as a supporting example.

   `## Source Projects`. One line per project: how it contributed *evidence*
   for the principle (not a summary of what happened in that project).

   `## Trigger`. The prompt or question that surfaced this.

5. **Write the file** to `{output_base}/insights/insight-{name}.md`. Get
   `output_base` from the sync script, which knows the user's settings:

   ```bash
   uv run "${CLAUDE_PLUGIN_ROOT}/scripts/sync-memory-to-obsidian.py" --output-dir
   ```

   If `${CLAUDE_PLUGIN_ROOT}` was not replaced with a path when this skill loaded, use this skill's base directory instead: the script is `<base directory>/../../scripts/sync-memory-to-obsidian.py`.
   Create the directory if needed. Append numeric suffix on collision.

6. **Confirm** the file path and the one-sentence principle to the user.

## Rules

- The `description` field must pass the transfer test: no project names, no
  PR numbers, no tool-specific jargon.
- Insights should be concise. If the body exceeds 40 lines, you're including
  too much project detail.
- This skill works from any project directory. Output always goes to
  `{output_base}/insights/`.
- Do not overwrite existing insight files.
