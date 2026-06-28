# cc-memory

A Claude Code plugin that gives your AI assistant a **persistent, self-organizing memory** that grows smarter across projects and sessions.

Claude Code's built-in auto-memory writes flat files. They accumulate without maintenance, contradict each other over time, and stay locked inside individual projects. The cc-memory plugin transforms this raw material into a living knowledge base: it detects cross-project patterns, forms higher-level concepts, tracks which knowledge is actively useful, and surfaces the right context at the right time.

## Why This Is Different

Most agent memory systems optimize for *retrieval*: store things, find similar things later. cc-memory optimizes for *understanding*: it detects that "always read config before invoking a tool" and "validate the OG image before posting to social media" are instances of the same structural pattern, despite having nothing in common on the surface.

This is inspired by Hofstadter and Sander's *Surfaces and Essences*, which argues that analogy-making (recognizing structural similarity across different domains) is the core cognitive act. cc-memory uses Claude itself as the analogy engine: the LLM reads your accumulated memories and finds the patterns that connect them.

The result is **concepts**: named abstractions distilled from concrete experiences across your projects. These concepts become part of your working knowledge in every future session.

### What you get that other memory systems don't

| Capability | cc-memory | Typical agent memory (Mem0, Letta, etc.) |
|------------|-----------|------------------------------------------|
| Cross-project pattern detection | Concepts formed from memories spanning multiple projects | Memories scoped to single conversations or agents |
| Structural analogy | Finds deep patterns regardless of surface differences | Embedding similarity (surface-level matching only) |
| Activation tracking | Knows which memories are actively useful vs. quietly decaying | All memories treated equally |
| Lifecycle governance | Staleness detection, triage, contradiction resolution | Accumulate-only, no maintenance |
| Human-readable corpus | Markdown files you can browse, edit, and version | Vector stores or databases you can't inspect |
| Obsidian integration | Browsable knowledge base with wikilinks and Map of Content | No knowledge browsing layer |
| No infrastructure | File-based, runs locally, no database or API server | Often requires Redis, Neo4j, or cloud services |

## How It Works

### The knowledge pipeline

```
  Session memories          Cross-project          Concepts surface
  accumulate per-project    patterns detected      in future sessions
  ┌─────────────┐          ┌──────────────┐       ┌─────────────────┐
  │  Project A   │    ┌───>│              │       │ ## Knowledge     │
  │  - feedback  │    │    │   /memory:   │       │ - verify-before- │
  │  - project   │────┘    │   distill    │──────>│   act            │
  │  - user      │         │              │       │ - search-before- │
  ├─────────────┤    ┌───>│  (analogy    │       │   create         │
  │  Project B   │    │    │   engine)    │       │ - authentic-     │
  │  - feedback  │────┘    │              │       │   voice          │
  │  - reference │         └──────────────┘       └─────────────────┘
  ├─────────────┤                                  Written to each
  │  Project C   │────┘                            project's MEMORY.md
  │  - feedback  │
  └─────────────┘

  SessionEnd hook           Periodic distillation   Auto-surfaced at
  syncs + tracks            (manual or suggested)   session start
  activation
```

**Step 1: Memories accumulate.** Claude Code writes memories during sessions: your preferences, architectural decisions, project context, reference links. These are markdown files with YAML frontmatter, stored per-project under `~/.claude/projects/`.

**Step 2: The sync hook runs.** At every session end, the plugin syncs changed memories to your Obsidian vault, tracks which memories were actively used (activation tracking), detects stale memories, and updates knowledge indexes.

**Step 3: Distillation finds patterns.** When you run `/memory:distill`, Claude reads the full memory corpus across all projects and looks for structural patterns. "Always verify state before acting" appears in 7 projects as different concrete rules. Claude recognizes the shared structure and creates a concept: `verify-before-act`.

**Step 4: Knowledge surfaces in sessions.** Each project's MEMORY.md gets a `## Knowledge` section listing the concepts relevant to that project. When Claude starts a session, it sees these entries and can read the full concept file when the situation matches. Your Go project and your Python project both benefit from `search-before-create` without you ever mentioning it again.

### Real concepts from real usage

These are actual concepts that cc-memory distilled from 60+ memories across 10 projects:

| Concept | What it captures | Projects contributing |
|---------|-----------------|----------------------|
| `verify-before-act` | Always read current state before acting; never assume defaults | 7 projects |
| `search-before-create` | Search for existing entities before creating new ones | 4 projects |
| `authentic-voice` | Write naturally, prioritize quality over detector evasion | 4 projects |
| `respect-user-state` | Never auto-modify user-controlled state without permission | 5 projects |
| `pipeline-discipline` | Execute multi-step workflows completely, don't shortcut | 3 projects |

Each concept file tracks its member memories with distance labels (core, related, peripheral) and evolves across distillation runs as new memories join or old ones lose relevance.

### Concept relationships

Concepts don't exist in isolation. The distill skill detects three types of relationships:

**Hierarchies**: `search-before-create` specializes `verify-before-act`. When distill detects that one concept's pattern is a narrower application of another's, it proposes a `specializes`/`generalizes` link. Hierarchy-aware knowledge surfacing means that if a parent concept is relevant to your project, its specializations are automatically surfaced too.

**Tension edges**: `pipeline-discipline` and `respect-user-state` can conflict when a destructive action is part of an automated pipeline. Tensions are recorded with a boundary description so Claude can navigate the trade-off explicitly rather than blindly applying one concept while ignoring the other.

**Evolution tracking**: Every distillation run records how each concept's membership and relationships changed. A concept gaining members across runs is becoming a core principle. One losing members may be splitting into more specific sub-concepts. Stable concepts are marked as such.

**Contradiction as creative signal**: When two memories contradict, distill asks whether a higher-level concept could reconcile both positions before defaulting to simple resolution. This is how new concepts emerge from productive tension, the core mechanism from Hofstadter's analogy-making theory.

### Activation tracking

Not all memories are equally useful. cc-memory tracks how often each memory is referenced across sessions:

- `referenced-count`: cumulative sessions where this memory was in working context
- `last-referenced`: date of the most recent session

This data feeds three systems:

1. **Smart staleness detection**: A memory referenced 15 times in the last month is never flagged as stale, even if it's a year old. A memory never referenced since creation gets flagged after 60 days instead of 90.
2. **Distillation prioritization**: Highly-activated memories across 3+ projects are flagged as priority concept candidates before the full corpus scan.
3. **Triage context**: When reviewing questioned memories, activation data helps you decide instantly: "referenced 12 times, keep" vs. "never referenced, delete."

## Getting Started

### Installation

```bash
git clone <repo-url> ~/Development/context-engineering/cc-memory
cd ~/Development/context-engineering/cc-memory
make install
```

This registers the plugin marketplace, installs the plugin, and adds the SessionEnd sync hook to `~/.claude/settings.json`.

### Post-install cleanup

The plugin replaces three sections that previously lived in your global `~/.claude/CLAUDE.md`. After installing, remove these from `~/.claude/CLAUDE.md`:

- **Memory Lifecycle Awareness** (status FSM and last-validated instructions)
- **Cross-Project Insights** (auto-detection trigger and insight format)
- **Entity Resolution for Memories** (search-before-create flow)

The plugin injects these instructions automatically.

### Verify

```bash
make check-hook    # Confirm the SessionEnd hook is registered
make validate      # Validate plugin manifests
```

In a new CC session, run `/memory:lint` to confirm the plugin is loaded.

## Commands

| Command | What it does |
|---------|-------------|
| `/memory:sync` | Sync CC memories to your Obsidian vault on demand |
| `/memory:lint` | Semantic health check: find contradictions, orphans, and gaps |
| `/memory:insight` | File a cross-project analysis as a permanent vault note |
| `/memory:distill` | Consolidate duplicates, resolve contradictions, form cross-project concepts |
| `/memory:triage` | Inbox-zero triage: auto-resolve perpetual feedback, interactively review the rest |

### /memory:sync

Manually trigger a full sync cycle. Normally runs automatically at session end.

```
/memory:sync            # Incremental (only changed files)
/memory:sync --force    # Full sync (reprocess everything)
```

The sync pipeline: scan for changes, transform frontmatter, inject wikilinks, generate the Map of Content, track activation, run staleness detection.

### /memory:lint

Semantic health check across all CC memories.

```
/memory:lint
```

Detects three types of issues:

- **Contradictions**: Two memories making opposing claims (e.g., "prefer bundled PRs" vs. "always split into small PRs"). Suggests scoping, merging, or retiring.
- **Orphans**: Memories with no connections to others. Suggests connecting or verifying relevance.
- **Gaps**: Topics referenced in multiple memories that lack a consolidating memory.

Reports but never modifies without your confirmation.

### /memory:insight

File a cross-project analysis as a permanent note.

```
/memory:insight                     # Auto-detect title
/memory:insight testing patterns    # Use provided title
```

The plugin also auto-detects when Claude produces cross-project analysis and offers to save it. The trigger: Claude must draw on stored memories from 2+ project directories, not just mention technologies.

### /memory:distill

Two-phase corpus distillation.

```
/memory:distill                    # Full corpus
/memory:distill kubernetes         # Focus on a topic
```

**Phase 1 (Consolidation)**: Merge duplicates, resolve contradictions, compress verbose entries.

**Phase 2 (Concept Formation)**: Scan the consolidated corpus for structural patterns recurring across 2+ projects with 3+ supporting memories. High-activation memories (referenced 5+ times across 3+ projects) are evaluated first. Each pattern becomes a concept file in the Obsidian vault.

The sync hook suggests distillation when 20+ new memories have accumulated since the last run.

### /memory:triage

Inbox-zero workflow for questioned memories.

**Pass 1 (automatic)**: Auto-revalidate perpetual feedback (timeless behavioral guidance like "use podman instead of docker"). These don't expire by age.

**Pass 2 (interactive)**: Present remaining questioned memories one at a time. For each: name, project, description, questioned-reason, and a preview. You choose: keep (revalidate), delete, or show full body first.

Auto-syncs to Obsidian after completing.

## The Memory Lifecycle

```
active --> questioned --> active (re-validated)
                     \-> deleted (no longer relevant)
```

- **active**: Claude uses this memory normally.
- **questioned**: Flagged for review. Claude mentions it needs verification.

Dead memories are deleted, not archived with a status flag. The Obsidian sync preserves historical copies.

**Automated staleness detection** runs at every session end:

| Condition | Threshold | Action |
|-----------|-----------|--------|
| Referenced within 30 days | Protected | Never flagged |
| Zero references, no activation data | 60 days | Flagged as `questioned (inactive)` |
| Has references but old `last-validated` | 90 days | Flagged as `questioned (age)` |
| No activation data (legacy memory) | 90 days | Flagged as `questioned (age)` |
| Project has no sessions | 60 days | All memories flagged `questioned (project-inactive)` |

### Entity resolution

Before creating a new memory, Claude searches existing memories to avoid duplicates:

1. **Keyword search**: Scan frontmatter `name` and `description` fields in the project and cross-project
2. **Semantic comparison**: Read the top 3 candidates and compare with the proposed memory
3. **Decision**: No match creates new; strong match offers update; partial match explains the difference

## Knowledge Surfacing

Concepts and insights live in the Obsidian vault. To make them available in CC sessions, the plugin writes a `## Knowledge` section to each project's MEMORY.md:

```markdown
## Knowledge
- [verify-before-act](~/Obsidian/.../concepts/verify-before-act.md) — Read current state before acting; 10 members from 7 projects
- [search-before-create](~/Obsidian/.../concepts/search-before-create.md) — Search for existing entities before creating new ones; 4 members
```

Each entry is one line. Claude sees these at session start and reads the full file when the situation matches.

### Context-aware hints

Knowledge entries can include context hints that describe when a concept is most relevant:

```markdown
- [verify-before-act](path) — Read current state before acting (when: debugging, implementing)
- [search-before-create](path) — Search for existing entities before creating new ones (when: implementing, refactoring)
```

The `(when: ...)` suffix tells Claude which activity types make this concept relevant. If you're in a writing session, Claude can skip concepts tagged only with `debugging`. This reduces token overhead without losing information.

Context tags use a controlled vocabulary of 8 activity types: `writing`, `debugging`, `reviewing`, `implementing`, `configuring`, `planning`, `researching`, `refactoring`. The vocabulary and skill-to-activity-type mappings are configurable in `config.yaml`.

**How context tags accumulate**:

1. At session end, the sync hook detects the session's activity type from skill invocations (e.g., invoking `systematic-debugging` maps to `debugging`)
2. Referenced memories gain the detected activity type in their `contexts` frontmatter field (capped at 8 tags per memory)
3. During distillation, member memory contexts are aggregated to concept level using frequency-based filtering (tags must appear in 2+ members for concepts with 3+ members)
4. Knowledge entries display the concept's context tags as `(when: ...)` hints

Concepts and insights without `contexts` fields appear without hints (backward compatible).

**Project-relevance filtering**: A concept only appears in a project's MEMORY.md if that project has memories in the concept's membership list. No participation, no Knowledge section.

## Obsidian Integration

The sync pipeline produces a browsable knowledge base in your Obsidian vault.

### Vault structure

```
~/Obsidian/vault/Claude-Memory/
├── MOC-Claude-Memory.md       # Map of Content (auto-generated)
├── Review-Needed.base         # Base view for questioned memories
├── concepts/                  # Cross-project structural patterns
│   ├── verify-before-act.md
│   ├── search-before-create.md
│   └── authentic-voice.md
├── insights/                  # Point-in-time cross-project analyses
│   └── insight-testing-patterns.md
├── project-a/                 # Synced memories from project A
├── project-b/                 # Synced memories from project B
└── ...
```

- **MOC**: Auto-regenerated index with type badges and status indicators, linking via wikilinks
- **Review-Needed.base**: Table view filtering on `status = questioned` with a "Days Stale" formula column
- **Wikilinks**: During sync, the plugin injects `[[wikilinks]]` where memory content matches existing vault notes

## Configuration

### Environment variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `OBSIDIAN_VAULT` | `~/Obsidian/ro14nd` | Path to Obsidian vault |
| `MEMORY_OUTPUT_DIR` | `Claude-Memory` | Subdirectory within vault |
| `MEMORY_SYNC_FORCE` | unset | Set to `1` for full sync |
| `STALENESS_INACTIVE_NO_REFS_DAYS` | `60` | Days before flagging zero-reference memories |
| `STALENESS_ACTIVE_PROTECTION_DAYS` | `30` | Days of recent reference that protect from staleness |
| `CONTEXTS_MAX_TAGS_PER_MEMORY` | `8` | Maximum context tags per memory file |
| `CONTEXTS_MAX_TAGS_PER_ENTRY` | `5` | Maximum context tags displayed per knowledge entry |

### Config file

`memory/knowledge/config.yaml`:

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

contexts:
  vocabulary:
    - writing
    - debugging
    - reviewing
    - implementing
    - configuring
    - planning
    - researching
    - refactoring
  skill_mapping:
    "blog:": writing
    "systematic-debugging": debugging
    "speckit-implement": implementing
    # ... see config.yaml for full mapping
  max_tags_per_memory: 8
  max_tags_per_entry: 5
```

Environment variables override config file values.

## Troubleshooting

### SessionEnd hook not running

```bash
make check-hook           # Verify registration
bash scripts/ensure-hook.sh  # Re-register (idempotent)
```

### Manual sync after hook failure

```
/memory:sync              # From any CC session
/memory:sync --force      # Full reprocess
```

### Plugin not loading

```bash
claude plugin list        # Should show memory@memory-plugin-development
make reinstall            # Full reinstall
```

## Architecture

| Component | Location | Purpose |
|-----------|----------|---------|
| Sync script | `memory/scripts/sync-memory-to-obsidian.sh` | SessionEnd hook: sync, activation tracking, staleness detection |
| Distill skill | `memory/skills/distill/SKILL.md` | Two-phase corpus distillation and concept formation |
| Lint skill | `memory/skills/lint/SKILL.md` | Semantic health check |
| Triage skill | `memory/skills/triage/SKILL.md` | Inbox-zero triage workflow |
| Insight skill | `memory/skills/insight/SKILL.md` | Cross-project insight filing |
| Sync skill | `memory/skills/sync/SKILL.md` | Manual sync wrapper |
| Config | `memory/knowledge/config.yaml` | Default configuration |
| Plugin manifest | `memory/.claude-plugin/plugin.json` | Plugin metadata for CC |

### Theoretical foundations

- Hofstadter & Sander, *Surfaces and Essences: Analogy as the Fuel and Fire of Thinking* (2013): Concept formation through structural analogy
- CoALA: Cognitive Architectures for Language Agents (Princeton, 2023): Working/episodic/semantic/procedural memory taxonomy
- semantic-memory (ACT-R activation model): Inspiration for activation tracking
- MemOS (MemCube metadata model): Inspiration for provenance tracking
