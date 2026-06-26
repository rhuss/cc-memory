# cc-memory

Claude Code plugin that turns ephemeral session knowledge into a persistent, maintained knowledge base. Every time Claude learns your preferences, discovers a cross-project pattern, or produces a useful analysis, that knowledge can survive the session and be available in every future session.

Without this plugin, Claude Code memories are flat files scattered across `~/.claude/projects/*/memory/` with no maintenance, no quality checks, and no way to browse them. The cc-memory plugin adds lifecycle management, Obsidian vault integration, semantic linting, and cross-project insight capture.

## What You Get

| Command | What it does |
|---------|-------------|
| `/memory:sync` | Sync CC memories to your Obsidian vault on demand |
| `/memory:lint` | Semantic health check: find contradictions, orphans, and gaps |
| `/memory:insight` | File a cross-project analysis as a permanent vault note |
| `/memory:distill` | Distill the corpus: consolidate duplicates, resolve contradictions, form cross-project concepts |
| `/memory:triage` | Inbox-zero triage: auto-resolve perpetual feedback, interactively review the rest, sync to Obsidian |

In addition, the plugin:
- Runs an automatic sync at the end of every CC session (SessionEnd hook)
- Detects stale memories and flags them for review (90-day threshold)
- Prevents duplicate memory creation via entity resolution
- Auto-detects when Claude produces cross-project analysis and offers to save it

## Installation

```bash
cd ~/Development/context-engineering/cc-memory
make install
```

This does three things:
1. Registers the marketplace and installs the plugin
2. Adds the SessionEnd sync hook to `~/.claude/settings.json`
3. Prints a reminder about post-install cleanup

### Post-Install Cleanup

The plugin's `CLAUDE.md` replaces three sections that previously lived in your global `~/.claude/CLAUDE.md`. After installing, remove these sections from `~/.claude/CLAUDE.md`:

- **Memory Lifecycle Awareness** (the status FSM and last-validated instructions)
- **Cross-Project Insights** (the auto-detection trigger and insight format)
- **Entity Resolution for Memories** (the search-before-create flow)

The plugin injects these instructions automatically when loaded. Keeping both copies would create duplicate, potentially conflicting guidance.

### Verify

```bash
make check-hook    # Confirm the SessionEnd hook is registered
make validate      # Validate plugin manifests
```

In a new CC session, run `/memory:lint` to confirm the plugin is loaded and working.

## Commands

### /memory:sync

Manually trigger a full sync cycle. Normally the sync runs automatically at session end, but you can invoke it directly after bulk edits or to verify the pipeline.

```
/memory:sync            # Incremental sync (only files changed since last run)
/memory:sync --force    # Full sync (reprocess all files)
```

The sync pipeline:
1. Scans `~/.claude/projects/*/memory/*.md` for changed files
2. Transforms CC frontmatter to Obsidian format (renames `type` to `memory-type`, adds `project` and `tags`)
3. Scans the vault for existing notes and injects `[[wikilinks]]` where names match
4. Generates or updates the Map of Content (MOC) index
5. Runs staleness detection and flags old memories

### /memory:lint

Semantic health check across all CC memories. Reads from the authoritative CC source (`~/.claude/projects/*/memory/`), not the synced Obsidian copies.

```
/memory:lint
```

The lint detects three types of issues:

**Contradictions**: Two memories that make opposing claims about the same subject. For example, "prefer bundled PRs for refactors" in one project and "always split into small PRs" in another. The report links both files and suggests resolution: scope the memories (add context about when each applies), retire one, or merge into a nuanced rule.

**Orphans**: Memories with no connections to other memories in either direction. Completely isolated in the memory graph. The report suggests connecting them, verifying they're still relevant, or retiring them.

**Gaps**: Topics referenced across multiple memories that lack a dedicated consolidating memory. If "Kubernetes" appears in four different project memories but no memory captures your overall Kubernetes approach, that's a gap.

The report presents recommendations but never modifies files without your explicit confirmation.

### /memory:insight

File the most recent cross-project analysis from the current session as a permanent note in the Obsidian vault.

```
/memory:insight                     # Auto-detect title from content
/memory:insight testing patterns    # Use provided title
```

The insight is saved to `~/Obsidian/ro14nd/Claude-Memory/insights/` with frontmatter linking back to the source projects. It appears in the MOC under an "Insights" section.

This is the manual trigger. The plugin also auto-detects when Claude produces cross-project analysis and offers to save it (see Auto-Detection below).

### /memory:distill

Two-phase distillation of the memory corpus. Phase 1 consolidates the corpus by merging duplicates, resolving contradictions, and compressing verbose entries. Phase 2 forms Hofstadter-inspired concepts from cross-project structural patterns.

```
/memory:distill                    # Full corpus distillation
/memory:distill kubernetes         # Focus on a specific topic
```

**Phase 1 (Consolidation)** scans all active memories across projects. Duplicates are merged automatically (richer description wins, the duplicate is marked as `revised`). Contradictions are presented one at a time for your resolution. Verbose entries are compressed while preserving essential meaning.

**Phase 2 (Concept Formation)** analyzes the consolidated corpus for structural patterns recurring across 2+ projects with 3+ supporting memories. Each pattern becomes a concept file stored in the Obsidian vault under `concepts/`. Concepts track their source memories with distance labels (core, related, peripheral) and evolve across distillation runs.

**Automatic suggestion**: When the sync hook detects 20+ new memories since the last distillation, it adds a suggestion line to `~/.claude/MEMORY.md`. Running distillation removes the suggestion.

**Knowledge surfacing**: After concept formation, distillation writes a `## Knowledge` section to each relevant project's MEMORY.md. This surfaces concepts and insights in future CC sessions without bloating the global CLAUDE.md. See [Knowledge Surfacing](#knowledge-surfacing) below.

## How It Works

### Automatic Sync (SessionEnd Hook)

Every time a CC session ends, the plugin's sync script runs automatically. It finds memory files that changed since the last sync, transforms them into Obsidian-compatible markdown, and writes them to the vault. A fresh session in a different project will see those changes reflected in the vault immediately.

The sync is incremental. Only files newer than the `.last-sync` marker get processed. A full sync of ~60 files takes about 2 seconds. The script uses atomic locking (mkdir-based, 60-second timeout) to prevent concurrent syncs from colliding.

### Belief Lifecycle

Every memory carries a `status` field in its frontmatter. Four states exist:

```
active --> questioned --> active (re-validated)
                     \-> revised (superseded by another memory)
                     \-> retired (no longer relevant)
```

- **active**: Normal state. Claude uses this memory without caveats.
- **questioned**: Flagged for review. Claude still sees this memory but mentions it needs verification. If the content is still accurate, Claude updates the status back to `active` and sets `last-validated` to today.
- **revised**: Superseded by another memory. The `superseded-by` field points to the replacement. Claude follows the link instead of using this memory.
- **retired**: No longer relevant. Claude skips it entirely.

Without lifecycle management, old memories persist indefinitely. A preference recorded during early project exploration might not apply after the project matures. A feedback memory might be superseded by newer, contradictory feedback. The lifecycle prevents Claude from acting on stale or outdated knowledge.

**Automated staleness detection** runs during every sync, using both age and activation data:
- **Active protection**: Memories referenced within the last 30 days are never flagged, regardless of age
- **Inactive flagging**: Memories with zero references are flagged at 60 days (tighter than the standard threshold)
- **Standard age threshold**: Memories with some references but old `last-validated` are flagged at 90 days
- **Legacy fallback**: Memories without activation data use the standard 90-day age-only threshold
- Projects with no CC sessions in 60 days get all their memories flagged as `questioned` with `questioned-reason: project-inactive`

You can review flagged memories in Obsidian via the `Review-Needed.base` view (see Obsidian Integration below).

### Activation Tracking

The sync hook tracks memory usage across sessions. Each memory file gains two optional frontmatter fields:

- `referenced-count`: How many sessions this memory was in working context (cumulative integer)
- `last-referenced`: Date of the most recent session where this memory was available (YYYY-MM-DD)

These fields are updated automatically during the SessionEnd sync. When a session runs in a project, all memories in that project's memory directory are considered "referenced" for that session (they were available in Claude's context via MEMORY.md).

Activation data feeds three systems:
1. **Staleness detection**: Active memories are protected; unused ones are flagged earlier
2. **Distillation**: Highly-activated memories across multiple projects are prioritized as concept candidates
3. **Triage**: Activation context helps decide whether to keep or delete questioned memories

### Entity Resolution

When Claude creates a new memory, it searches existing memories first to avoid duplicates. The search follows a two-phase flow:

**Phase 1 (keyword search)**: Search frontmatter `name` and `description` fields using `rg` in the current project's memory directory, then cross-project in the Obsidian vault.

**Phase 2 (semantic comparison)**: For the top 3 candidates from Phase 1, read the body and compare semantically with the proposed new memory.

**What happens next depends on the match quality:**
- No matches: create the new memory normally
- Strong match (same topic, same scope): offer to update the existing memory instead
- Partial match (same broad topic, different aspect): mention the related memory, explain why creating a new one
- Multiple candidates: present them and let you decide

This prevents the corpus from filling up with overlapping memories that say slightly different things about the same topic.

### Knowledge Surfacing

Concepts and insights created by distillation live in the Obsidian vault, which CC doesn't auto-load. To bridge this gap, the plugin writes a `## Knowledge` section to each project's MEMORY.md with one-line entries pointing to relevant knowledge files.

```
## Knowledge
- [verify-before-act](/Users/you/Obsidian/vault/Claude-Memory/concepts/verify-before-act.md) — always read current state before acting
- [testing-patterns](/Users/you/Obsidian/vault/Claude-Memory/insights/insight-testing-patterns.md) — cross-project testing comparison
```

Each entry is one line: name, absolute path, and one-line description. Claude sees these entries when starting a session and can read the full knowledge file on demand when the situation matches.

**When entries are written:**
- After `/memory:distill` completes (Phase 3 refreshes all indexes)
- On every SessionEnd hook run (keeps entries current between distillation runs)

**Project-relevance filtering**: A knowledge entry only appears in a project's MEMORY.md if that project has memories listed in the knowledge file's membership (concepts) or source-projects (insights). A project with no participation in any concept or insight gets no Knowledge section.

**Knowledge types are unified**: Concepts, insights, and future beliefs all appear in the same `## Knowledge` section. The type is distinguished by the knowledge file's frontmatter (`type: concept|insight|belief`), not by the index.

### Cross-Project Insight Auto-Detection

When Claude produces a response that draws on stored knowledge from two or more CC project directories, it offers to save the analysis as a permanent insight note. This captures cross-project synthesis before it vanishes with the session.

The trigger condition is specific: Claude must actually draw on project-specific memories, not just mention technologies or project names. Simply saying "Kubernetes and Go" doesn't trigger it. Comparing how you handle testing in your Go project vs. your Python project, using stored memories from both, does.

When triggered, Claude describes what would be filed (one sentence) and asks for confirmation. On acceptance, it writes the insight note with structured sections: Key Findings, Source Projects, and the original trigger prompt.

## Use Cases

### A new session picks up preferences from past sessions

You tell Claude "use podman instead of docker" during a session in project A. Claude saves a feedback memory. Two weeks later, you start a session in project B. Claude reads the memory and uses podman without being told again.

With lifecycle management, if you later switch back to docker for a specific project, you can scope the memory or retire it. Without the plugin, the old preference would persist invisibly.

### Cross-project patterns surface automatically

You're working on a testing strategy in project C. Claude's analysis references testing preferences from project A and architectural patterns from project B. The plugin detects the cross-project nature and offers to file the synthesis as an insight. Next month, when you start a new project, that insight is available in the vault for Claude to reference.

### Stale memories get flagged and reviewed

A memory from 6 months ago says "the CI pipeline uses Jenkins." Since then, you migrated to GitHub Actions but never updated the memory. The staleness detector flags it as `questioned` after 90 days. When you open the `Review-Needed.base` view in Obsidian, it shows up with a "Days Stale" column. You can retire it, update it, or confirm it's still valid.

### Insights compound across sessions

In January, you filed an insight comparing error handling patterns across three Go projects. In March, you're designing error handling for a new project. Claude finds the insight via the `Claude-Memory/insights/` directory and uses it as a starting point, building on analysis that would otherwise have been lost.

### Lint catches contradictions before they cause confusion

Over months of work, you've accumulated 60+ memories across 40 projects. Two feedback memories conflict: one says "prefer single bundled PRs" and another says "always split into small PRs." Running `/memory:lint` catches this, links both files, and suggests scoping each to its applicable context.

## Obsidian Integration

The sync pipeline writes to an Obsidian vault, producing a browsable knowledge base from CC memories.

### Vault Structure

```
~/Obsidian/ro14nd/Claude-Memory/
├── MOC-Claude-Memory.md       # Map of Content (auto-generated index)
├── Review-Needed.base         # Obsidian Base view for questioned memories
├── concepts/                  # Distilled cross-project concepts
│   ├── search-before-create.md
│   └── fail-fast-validate-early.md
├── insights/                  # Cross-project insight notes
│   ├── insight-testing-patterns.md
│   └── insight-error-handling.md
├── project-a/                 # Memories from project A
│   ├── feedback-testing.md
│   └── project-architecture.md
├── project-b/                 # Memories from project B
│   └── user-role.md
└── ...
```

### Map of Content (MOC)

The MOC is regenerated on every sync. It lists all memories grouped by project, with badges showing memory type (`[feedback]`, `[project]`, `[user]`, `[reference]`) and status indicators for non-active memories (`[questioned]`, `[retired]`). Each entry links to the memory note via wikilink.

### Review-Needed.base

An Obsidian Base view that filters on `status = questioned` and `tags contains claude-memory`. Shows a table with columns: file name, project, type, description, questioned-reason, last-validated, and a formula-computed "Days Stale" column. Open this view to triage flagged memories.

### Wikilinks

During sync, the plugin scans the vault for existing note filenames in configured directories (`04-Zettelkasten/permanent`, `01-Projects`). When a memory mentions a term that matches an existing note name, it injects a `[[wikilink]]`. This connects memories to your broader knowledge graph without manual linking.

## Configuration

### Environment Variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `OBSIDIAN_VAULT` | `~/Obsidian/ro14nd` | Path to Obsidian vault |
| `MEMORY_OUTPUT_DIR` | `Claude-Memory` | Subdirectory within vault for synced memories |
| `MEMORY_SYNC_FORCE` | unset | Set to `1` to force full sync (ignore `.last-sync`) |
| `STALENESS_INACTIVE_NO_REFS_DAYS` | `60` | Days before flagging memories with zero references |
| `STALENESS_ACTIVE_PROTECTION_DAYS` | `30` | Days of recent reference that protect from staleness |

### Config File

`memory/knowledge/config.yaml` contains defaults:

```yaml
vault_path: ~/Obsidian/ro14nd
output_dir: Claude-Memory

wikilink_scan_dirs:
  - 04-Zettelkasten/permanent
  - 01-Projects

staleness:
  validation_threshold_days: 90
  project_inactivity_days: 60
  inactive_no_refs_threshold_days: 60
  active_protection_days: 30

distillation:
  suggestion_threshold: 20
  concepts_dir: concepts
```

Environment variables override config file values.

## Troubleshooting

### The SessionEnd hook keeps getting dropped

This is a known issue. Other tools or plugin reinstalls can overwrite `~/.claude/settings.json` and remove the hook entry. Check and re-register:

```bash
# Check if the hook is registered
make check-hook

# Re-register if missing
bash scripts/ensure-hook.sh
```

The `ensure-hook.sh` script is idempotent. It checks for the existing entry before adding, and updates the path if it finds the old location (`~/.claude/hooks/`).

### Manual sync after hook failure

If the hook didn't run (session crashed, hook was missing), sync manually:

```bash
# From anywhere:
~/.claude/hooks/sync-memory-to-obsidian.sh

# Or from the plugin project:
make check-hook && /memory:sync
```

### Plugin not loading

Verify the plugin is installed and the marketplace is registered:

```bash
claude plugin list              # Should show memory@memory-plugin-development
make validate                   # Should pass both marketplace and plugin validation
```

If missing, reinstall:

```bash
make reinstall
```

### Sync produces no output

Check the `.last-sync` marker. If it's newer than all memory files, the incremental sync has nothing to process. Force a full sync:

```
/memory:sync --force
```

## Architecture

### What lives where

| Component | Location | Purpose |
|-----------|----------|---------|
| Plugin manifests | `memory/.claude-plugin/plugin.json` | Plugin metadata for CC |
| Marketplace | `.claude-plugin/marketplace.json` | Local development marketplace |
| Plugin instructions | `CLAUDE.md` (project root) | Auto-injected into CC sessions |
| Sync script | `memory/scripts/sync-memory-to-obsidian.sh` | The sync pipeline (811 lines bash) |
| Sync skill | `memory/skills/sync/SKILL.md` | Skill wrapper for manual sync |
| Lint skill | `memory/skills/lint/SKILL.md` | Semantic health check logic |
| Insight skill | `memory/skills/insight/SKILL.md` | Insight filing logic |
| Distill skill | `memory/skills/distill/SKILL.md` | Two-phase corpus distillation and concept formation |
| Hook scripts | `scripts/ensure-hook.sh`, `scripts/check-hook.sh` | Hook registration and verification |
| Config | `memory/knowledge/config.yaml` | Default configuration |

### Migration from standalone pieces

This plugin consolidates code that previously lived in three places:

| Before | After | What moved |
|--------|-------|------------|
| `~/.claude/hooks/sync-memory-to-obsidian.sh` | `memory/scripts/sync-memory-to-obsidian.sh` | Sync pipeline + staleness detection |
| `~/.claude/commands/memory-lint.md` | `memory/skills/lint/SKILL.md` | Lint skill |
| `~/.claude/commands/file-insight.md` | `memory/skills/insight/SKILL.md` | Insight skill |
| Three sections in `~/.claude/CLAUDE.md` | `CLAUDE.md` (plugin root) | Lifecycle, insights, entity resolution instructions |

After validating the plugin works, remove the old standalone files. The `make install` output reminds you which sections to remove from `~/.claude/CLAUDE.md`.

### Design history

- **Spec 003** (memory sync): Built the original SessionEnd hook
- **Spec 004** (belief lifecycle): Added status fields, staleness detection, Review-Needed.base
- **Spec 005** (memory wiki patterns): Defined insights, lint, and entity resolution
- **Brainstorm 12** (cc-memory plugin): Decided to consolidate into a plugin
- **Brainstorm 11** (LLM wiki patterns): Inspired by Karpathy's LLM Wiki and the Ars Contexta plugin
