# cc-memory Plugin

Claude Code plugin for memory knowledge management: sync to Obsidian, semantic linting, cross-project insights, and memory lifecycle governance.

## Commands

| Command | Purpose |
|---------|---------|
| `/memory:sync` | Manually trigger memory sync to Obsidian vault |
| `/memory:lint` | Run semantic health check across all memories |
| `/memory:insight` | File cross-project analysis as a persistent note |
| `/memory:distill` | Distill corpus: consolidate duplicates, resolve contradictions, form concepts |
| `/memory:triage` | Inbox-zero triage: auto-resolve perpetual feedback, interactively review the rest, sync to Obsidian |

## Memory Lifecycle Awareness

When working with auto memory files, respect the lifecycle `status` field in frontmatter:

- **`active`**: Use the memory normally. This is the default when no status field is present.
- **`questioned`**: Do not rely on this memory without verification. Check the `questioned-reason` field and verify the memory's content against the current project state before using it. If the memory is still accurate, update its status to `active` and set `last-validated` to today's date.

Memories that are no longer valid should be **deleted**, not kept with a status flag. Dead memories create noise and are easy to overlook. The Obsidian sync preserves historical copies, so no information is lost.

When creating a new memory, always include `last-validated: YYYY-MM-DD` (today's date) in the frontmatter alongside name, description, and type.

When updating an existing memory, set `last-validated` to the current date to prevent staleness detection from flagging it.

## CC Memory Internals

How Claude Code loads and resolves project memory (discovered through eval testing):

**Project identity**: CC identifies a project by its git root. A directory without `.git` has no project identity, and CC will not load memory for it. This applies to both interactive sessions and `claude --print`.

**Path encoding**: CC encodes project paths by replacing both `/` and `.` with `-`. For example, `/Users/rhuss/.claude/eval/` encodes to `-Users-rhuss--claude-eval-`. The double dash comes from `/` becoming `-` followed by `.` also becoming `-`.

**Memory loading**: CC loads memory files that are indexed in `MEMORY.md` at `~/.claude/projects/<encoded-path>/memory/MEMORY.md`. Files in the `memory/` directory that are not listed in MEMORY.md are not loaded. Each entry follows the format: `- [name](filename.md) -- description`.

**Memory influence on behavior**: Memory files are loaded as context, not hard directives. Conventions that contradict strong training priors (e.g., "use yq instead of jq for JSON") may be ignored. Conventions with no competing prior (e.g., unusual variable naming) are reliably followed. Prompts that reference "project conventions" or "project preferences" trigger memory consultation more reliably than generic factual questions.

## Knowledge Surfacing

Each project's MEMORY.md may contain a `## Knowledge` section with one-line entries pointing to concepts and insights relevant to that project. These entries are written automatically by the SessionEnd sync hook and by `/memory:distill`.

When you see a knowledge entry like `- [verify-before-act](path) — description`, read the linked file when the current task matches the pattern. The knowledge file contains the full context (membership, related concepts, evolution history).

Some knowledge entries include trigger phrases: `- [name](path) — description | Trigger: keyword1, keyword2`. When your current task matches any of the listed trigger keywords, read the linked concept file before proceeding. Triggers make concept activation explicit rather than relying on pattern matching alone.

Do NOT modify the `## Knowledge` section manually. It is regenerated on every sync and distillation run.

## Cross-Project Insights

Previously filed cross-project insights are stored in `~/Obsidian/ro14nd/Claude-Memory/insights/`. When working on a task that spans multiple projects or technologies, check this directory for relevant prior analysis before starting fresh. Use `rg "topic" ~/Obsidian/ro14nd/Claude-Memory/insights/` to search.

### Auto-Detection

When producing a response that references memories or knowledge from 2+ distinct CC project directories, offer to save the analysis as a persistent insight note. This captures cross-project synthesis before it vanishes with the session.

**Trigger condition**: The response draws on stored project-specific knowledge from at least two different CC project directories. Merely mentioning technologies or project names without drawing on stored project-specific knowledge does not qualify.

**When triggered**:
1. After delivering the analysis, offer to save it: briefly describe what would be filed (one sentence) and ask the user to confirm.
2. On acceptance, write a markdown note to `~/Obsidian/ro14nd/Claude-Memory/insights/insight-{slugified-name}.md` with:
   - Frontmatter: `name` (kebab-case slug), `description` (one-line summary), `type: insight`, `source-projects` (list of contributing project names), `created-date` (YYYY-MM-DD), `tags: [claude-memory, insight]`
   - Body sections: **Key Findings** (3-5 bullets), **Source Projects** (how each project contributed), **Trigger** (the original prompt)
3. Create the `insights/` directory if it does not exist: `mkdir -p ~/Obsidian/ro14nd/Claude-Memory/insights`
4. On decline, proceed normally. Do not re-prompt about the same output.

## Entity Resolution for Memories

Before creating any new memory, search for existing memories that cover the same topic. Follow the "search first, edit if match, create only if new" pattern.

**Two-phase search flow**:

1. **Phase 1, keyword search**: Use `rg` to search frontmatter `name` and `description` fields for keywords related to the proposed memory.
   - First search the current project's memory directory: `~/.claude/projects/<current>/memory/`
   - Then search cross-project via: `~/Obsidian/ro14nd/Claude-Memory/`
   - Example (current project): `rg -l "testing" ~/.claude/projects/<current>/memory/ --glob '*.md' --glob '!MEMORY.md'`
   - Example (cross-project): `rg -l "testing" ~/Obsidian/ro14nd/Claude-Memory/ --glob '*.md' --glob '!MOC-*.md'`

2. **Phase 2, semantic comparison**: For the top candidates (3 or fewer) from Phase 1, read the body content and compare semantically with the proposed new memory.

**Decision flow**:
- **No matches**: Create new memory (current behavior, unchanged)
- **Strong match** (same topic, same scope): Present the existing memory to the user and offer to update it, or create a new one with differentiated scope
- **Partial match** (same broad topic, different specific aspect): Mention the related memory and explain why creating a new one rather than updating
- **Multiple candidates** (2-3 matches): Present the top candidates and let the user decide

This search-first behavior applies to all memory types (user, feedback, project, reference).

<!-- SPECKIT START -->
For additional context about technologies to be used, project structure,
shell commands, and other important information, read the current plan
at specs/009-eval-v2-concept-triggers/plan.md
<!-- SPECKIT END -->
