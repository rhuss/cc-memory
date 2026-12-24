---
name: memory:distill
version: 0.2.0
description: |
  Distill the memory corpus: consolidate duplicates, resolve contradictions,
  compress verbose entries, and form cross-project concepts from structural
  patterns. Two-phase execution: consolidation then concept formation.
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - Grep
---

# Memory Distill

Two-phase distillation of the Claude Code memory corpus. Phase 1 consolidates (dedup, merge, compress, resolve contradictions). Phase 2 forms Hofstadter-inspired concepts from cross-project structural patterns. Phase 3 reports results and updates timestamps.

## Configuration

Read `memory/knowledge/config.yaml` from the plugin directory to get:
- `distillation.suggestion_threshold`: number of new memories before suggesting distillation
- `distillation.concepts_dir`: subdirectory name for concept files (default: `concepts`)

Construct paths:
- **Output base**: the folder that `uv run "${CLAUDE_PLUGIN_ROOT}/scripts/sync-memory-to-obsidian.py" --output-dir` prints. Never take it from `config.yaml`, because environment variables can override it. If `${CLAUDE_PLUGIN_ROOT}` was not replaced with a path when this skill loaded, use this skill's base directory instead: the script is `<base directory>/../../scripts/sync-memory-to-obsidian.py`.
- **Concepts dir**: `{output_base}/{concepts_dir}` (by default `~/claude-vault/Claude-Memory/concepts`)

## Phase 1: Scan and Consolidate

### Step 1.1: Scan the Corpus

Scan all memory directories: `~/.claude/projects/*/memory/*.md`

Exclude:
- `MEMORY.md` index files
- Files in non-memory subdirectories

For each file, read frontmatter and body. Parse these frontmatter fields:
- `name`, `description`, `type` (metadata.type)
- `status` (default: `active` if absent)
- `last-validated`, `superseded-by`, `questioned-reason`
- `referenced-count` (integer, default 0 if absent)
- `last-referenced` (YYYY-MM-DD date, may be absent)

### Step 1.2: Filter by Lifecycle

- **Include**: memories with status `active` or `questioned` (or no status field)

Track these counts for the report:
- Total files scanned
- Files included (active + questioned)
- Number of distinct projects

If no memories are found after filtering, report: "No active memories to distill." and stop.

If the user provided a focus topic argument, further filter to only memories whose name, description, or body content relates to that topic. Report how many memories were filtered by topic.

### Step 1.3: Detect Duplicates

Identify memories that express the same structural pattern in different words. Two memories are duplicates when:
- They describe the same preference, pattern, or fact
- They apply to the same context or scope
- One is essentially a rewording of the other

Group duplicates together. For each group, identify the **canonical** memory (the one with the richer description, more recent `last-validated`, or more specific scope).

### Step 1.4: Merge Duplicates

For each duplicate group, automatically:
1. Keep the canonical memory. If the duplicate has useful details not in the canonical, incorporate them into the canonical's body.
2. Delete each duplicate file with `rm` via Bash.
3. Use `sed`/`awk` via Bash for memory file modifications. CC restricts Write/Edit to the current project scope, but memory files live across all project directories under `~/.claude/projects/`.
4. Track each merge action for the report (which files were merged into which canonical).

### Step 1.5: Detect Contradictions

Identify memories making opposing claims about the same subject. This includes:
- Direct contradictions (memory A says X, memory B says not-X)
- Scope conflicts (memory A gives blanket advice that memory B narrows to a specific context, without acknowledging the scope difference)
- Cross-project contradictions (same pattern handled differently in different projects without context explaining why)

For lifecycle status precedence when evaluating contradictions: `active` memories take precedence over `questioned` memories. If an active memory contradicts a questioned one, the active memory is likely more current.

### Step 1.6: Resolve Contradictions Sequentially

Present each contradiction **one at a time** to the user. For each contradiction:

1. Show both memories with full context:
   - Project name, file path, type, status
   - Full body content of each memory
2. Explain the specific contradiction
3. **Before offering standard resolution**, ask whether a higher-level concept could reconcile both positions:
   - Suggest a concept name and pattern that would encompass both memories as valid instances
   - Example: memories "prefer small PRs" and "bundle related changes" could reconcile as concept "scope-PRs-by-coherence" with pattern "scope PRs by logical coherence, not arbitrary size limits"
   - If the user accepts the reconciliation: create a new concept file with both memories as core members and the reconciliation as the pattern description. The contradiction is resolved by the concept (both memories are valid in different contexts). Skip the standard resolution options.
   - If the user declines: proceed to standard resolution options below
4. Offer standard resolution options:
   - **Scope**: Add context to each memory clarifying when it applies (e.g., "this applies to Go projects" vs "this applies to Python projects")
   - **Delete one**: Delete the outdated memory file
   - **Merge**: Combine into a single nuanced memory
   - **Skip**: Leave both as-is for now
5. Wait for the user's choice before presenting the next contradiction
6. Apply the chosen resolution immediately
7. Record the resolution (or skip) in the report, including whether a reconciling concept was offered and accepted/declined

### Step 1.7: Compress Verbose Entries

Identify memories that can be expressed more concisely without losing essential meaning. A memory is verbose when:
- The body restates the description in different words
- The body contains filler phrases or unnecessary qualifications
- The same point is made multiple times within the body

For each verbose memory:
1. Generate a compressed version preserving essential meaning
2. Update the memory file with the compressed content
3. Set top-level `last-validated` to today's date (not under `metadata:`, the staleness detection requires top-level)
4. Track the compression for the report (original vs compressed length)

### Step 1.8: Edge Cases

- **Empty corpus**: If no memories pass the filter, report "No active memories to distill." and skip to Phase 3.
- **User declines all suggestions**: Track what was skipped. Report the skipped items in the summary.
- **Single-project corpus**: Consolidation still works (dedup/compress within one project), but note in the report that cross-project analysis requires memories from multiple projects.

## Phase 2: Concept Formation

After consolidation, analyze the (now cleaned) corpus for structural patterns that recur across projects.

### Step 2.0: High-Activation Candidate Pre-Scan

Before full pattern detection, identify memories with high activation scores as priority concept candidates:

1. Filter memories with `referenced-count >= 5`
2. Group these by structural similarity (name, description, body content)
3. Identify groups that span 3+ distinct project directories
4. Present these as **high-priority concept candidates** before the full corpus scan

If high-activation candidates are found, report them:
```
High-activation concept candidates (referenced 5+ times across 3+ projects):
- "verify before acting" pattern: 3 memories across projects X, Y, Z (avg referenced-count: 12)
- "search before creating" pattern: 4 memories across projects A, B, C, D (avg referenced-count: 8)
```

These candidates should be evaluated first during pattern detection. Memories with zero or low activation are still analyzed but deprioritized.

### Step 2.1: Pattern Detection

Analyze the consolidated corpus for **structural patterns**: recurring approaches, principles, or heuristics that appear across 2+ projects with 3+ supporting memories. Prioritize memories identified as high-activation candidates in Step 2.0.

A structural pattern is NOT:
- A technology preference (that's a feedback memory)
- A project-specific convention (that's scoped to one project)
- A surface-level keyword match (same word used in different contexts)

A structural pattern IS:
- The same problem-solving approach applied in different domains
- An architectural principle manifested across unrelated projects
- A workflow heuristic that recurs regardless of technology stack

Example: "search before create" appears as entity resolution in memories, dedup in data pipelines, and cache-check-before-compute in APIs. The surface implementations differ, but the structural pattern is the same.

### Step 2.2: Check Existing Concepts

Read all files in the concepts directory (`{output_base}/{concepts_dir}/`). For each detected pattern, compare against existing concepts to avoid duplicates.

If a detected pattern matches an existing concept:
- Flag it for **update** (Step 2.6, handled in concept evolution)
- Do NOT create a new concept file

If no concepts directory exists, create it.

### Step 2.3: Create Concept Files

For each new pattern (not matching an existing concept), create a concept file at `{concepts_dir}/{name}.md`:

```markdown
---
name: {kebab-case-slug}
description: {one-line summary of the analogical pattern}
type: concept
status: active
created: {today YYYY-MM-DD}
last-distilled: {today YYYY-MM-DD}
source-count: {number of distinct source memories}
membership-count: {total members across all distance levels}
specializes: []
generalizes: []
tensions: []
contexts: {aggregated from Step 2.3b, or omit if empty}
---

## Pattern

{Prose description of the structural analogy. What is the common pattern?
How does it manifest differently across domains? Why is it significant?}

## Membership

### Core
{Memories that directly exemplify the pattern}
- `{project}/{filename}` — {why this memory is a core example}

### Related
{Memories that share the pattern with variations}
- `{project}/{filename}` — {how this memory relates, what varies}

### Peripheral
{Memories with surface-level similarity only}
- `{project}/{filename}` — {the surface connection}

## Related Concepts

{Wikilinks to other concepts with context annotations}
- [[{concept-name}]] — {when this relationship is strong}

## Evolution

- {today}: Created with {source-count} sources from {project-count} projects
```

### Step 2.3b: Aggregate Context Tags for New Concepts

After determining a new concept's membership in Step 2.3, derive its `contexts` field from member memory context tags:

1. For each member memory (core, related, and peripheral), read the `contexts` YAML list from frontmatter
2. If a member memory has malformed or unparseable `contexts`, skip that member's contexts and note the issue in the report (EH-005)
3. Count the frequency of each context tag across all members
4. Apply the frequency threshold:
   - If the concept has **3 or more** members: keep only tags appearing in **2 or more** members
   - If the concept has **fewer than 3** members: keep **all** tags (every data point matters)
5. Sort the resulting tags alphabetically
6. Write the `contexts` list to the concept's frontmatter (after `tensions`)

Example: A concept with 5 members whose contexts are `[debugging, reviewing]`, `[debugging]`, `[implementing]`, `[debugging, configuring]`, `[]` → tag counts: debugging=3, reviewing=1, implementing=1, configuring=1 → threshold ≥2 → result: `contexts: [debugging]`.

If no member memories have `contexts` fields, omit the `contexts` field from the concept (backward compatible).

### Step 2.4: Classify Membership

For each source memory in a concept, classify its distance:
- **Core**: Directly exemplifies the pattern. The pattern IS what this memory describes.
- **Related**: Shares the pattern with variations. The pattern is present but not the primary focus.
- **Peripheral**: Surface-level similarity only. Uses similar words but the underlying pattern is different.

### Step 2.5: Detect Concept Hierarchies

After concepts are formed/updated, compare each pair for hierarchy signals:

1. **Explicit prose**: Scan the Related Concepts section for phrases like "a specialization of X", "a narrower form of X", "generalizes Y"
2. **Pattern subsumption**: If concept A's pattern is a narrower application of concept B's pattern (e.g., "search before creating" is a specific case of "verify before acting"), A specializes B
3. **Membership overlap**: If concept A's core members are a strict subset of concept B's membership, A may specialize B

For each detected hierarchy:
1. Present the relationship to the user with evidence (which signals triggered detection)
2. **Circular check**: Before accepting, verify the inverse link does not already exist. Reject if accepting would create A specializes B AND B specializes A.
3. On acceptance: add `specializes: [B]` to concept A's frontmatter AND `generalizes: [A]` to concept B's frontmatter. Both sides must be updated.
4. On rejection: note in the report and move on

Hierarchy links are always bidirectional: if A specializes B, then B generalizes A.

### Step 2.5b: Detect Tension Edges

After hierarchy detection, identify concept pairs that can conflict in the same context:

1. Find concept pairs sharing 2+ members (from any distance level)
2. For each pair, evaluate: can their patterns pull in different directions when applied to the same situation?
3. If tension exists, formulate a one-line boundary description (the context where the conflict arises)

For each detected tension:
1. Present it to the user: "Concepts X and Y share N members and can conflict when [boundary]. Record this tension?"
2. On acceptance: add a `tensions` entry to both concept files:
   ```yaml
   tensions:
     - concept: {other-concept-name}
       boundary: "{one-line conflict description}"
   ```
3. On rejection: note in the report

Tension edges are always bidirectional: if A has tension with B, B has tension with A.

### Step 2.6: Update Existing Concepts

When a detected pattern matches an existing concept:

**Before making changes**, capture the concept's current state:
- Current `membership-count` (from frontmatter)
- Current `specializes`, `generalizes`, `tensions` lists (from frontmatter)
- Current member names (from Membership section)

**Apply updates**:
1. Update the membership list: add new members, remove members whose source memories were deleted during consolidation
2. Reclassify existing members if the pattern understanding has deepened
3. Update `last-distilled` to today's date
4. Update `source-count` and `membership-count`
5. **Aggregate and merge context tags**:
   a. Read the concept's existing `contexts` list from frontmatter (these may include manually-set tags)
   b. Collect `contexts` from all current member memories (core, related, peripheral). If a member has malformed `contexts`, skip it and note the issue (EH-005)
   c. Count tag frequencies across members and apply the same threshold as Step 2.3b (≥2 for concepts with 3+ members, all tags for smaller concepts)
   d. **Merge** the newly aggregated tags with the existing concept `contexts` (union, no duplicates). Manual entries already on the concept are never removed by aggregation — only new tags are added
   e. Sort the merged list alphabetically and write to frontmatter

**Track evolution** by comparing old state to new state. Append a timestamped entry to the `## Evolution` section:

- If members were added: `{date}: Added {N} members: {list}. Now {count} members from {project_count} projects.`
- If members were removed: `{date}: Lost {N} members: {list}. Now {count} members.`
- If relationships changed: `{date}: Added specializes link to {concept}. Added tension with {concept}: "{boundary}".`
- If contexts changed: `{date}: Updated contexts: added {list of new tags}. Now: [{full list}].`
- If nothing changed: `{date}: Stable (no changes).`

Always append an entry, even for stable concepts. The Evolution section is append-only and provides a complete history of the concept's development across distillation runs.

### Step 2.7: Detect Concept Merges

If two concepts' memberships now largely overlap (>50% shared core+related members), suggest a merge to the user:
1. Show both concepts with their memberships
2. Explain the overlap
3. If user approves: create merged concept, mark originals as `status: merged` with `superseded-by: {merged-name}`
4. If user declines: note in the report

### Step 2.8: Apply Lifecycle

- **Viability threshold**: A concept needs at minimum 2 source memories from 2 projects.
- Concepts below threshold: set `status: questioned` in frontmatter.
- Previously `questioned` concepts still below threshold after this distillation run: delete the concept file.

### Step 2.9: Context-Window Overflow

If the corpus is too large to fit in context:
1. Do NOT attempt partial processing silently
2. Report the limitation clearly:
   ```
   Corpus size ({count} memories, ~{token_estimate} tokens) exceeds context capacity.
   Options:
   - Run with a focus topic: /memory:distill {suggested_topic}
   - Wait for the semantic memory layer (brainstorm #14)
   ```
3. Stop execution gracefully

## Phase 3: Report and Cleanup

### Step 3.1: Summary Report

Output a structured report:

```markdown
# Distillation Report

**Date**: {today}
**Scanned**: {total_scanned} memories across {project_count} projects
**Included**: {included_count} (active + questioned)
**Included**: {included_count} (active + questioned)

## Consolidation

### Duplicates Merged
{list of merges: "Merged {duplicate} into {canonical}" or "No duplicates found."}

### Contradictions Resolved
{list of resolutions with chosen action, or "No contradictions found."}

### Entries Compressed
{list of compressed entries with before/after lengths, or "No verbose entries found."}

## Concepts

### New Concepts Created
{list of new concepts with source count and project count, or "No new concepts."}

### Concepts Updated
{list of updated concepts with what changed, or "No concepts updated."}

### Concepts Merged
{list of merged concepts, or "No concept merges."}

### Lifecycle Changes
{list of status transitions, or "No lifecycle changes."}

## Summary

{One-line summary: e.g., "Merged 3 duplicates, resolved 1 contradiction, created 2 concepts, updated 1 concept."}
```

### Step 3.2: Update Timestamps

Update the `.last-distill` file in the output directory:
```bash
touch "{output_base}/.last-distill"
```

### Step 3.3: Remove Distillation Suggestion

If a distillation suggestion line exists in `~/.claude/MEMORY.md`, remove it:
```bash
sed -i '' '/Distillation suggested/d' ~/.claude/MEMORY.md 2>/dev/null || true
```

On Linux (no `-i ''` form):
```bash
sed -i '/Distillation suggested/d' ~/.claude/MEMORY.md 2>/dev/null || true
```

Detect platform first and use the appropriate form.

### Step 3.4: Refresh Knowledge Indexes

After distillation completes, run this plugin's sync script. Its last phase, `refresh_all_knowledge_indexes`, refreshes the `## Knowledge` section in each project's MEMORY.md:

```bash
uv run "${CLAUDE_PLUGIN_ROOT}/scripts/sync-memory-to-obsidian.py"
```

If `${CLAUDE_PLUGIN_ROOT}` was not replaced with a path when this skill loaded, use this skill's base directory instead: the script is `<base directory>/../../scripts/sync-memory-to-obsidian.py`. Never locate it with `find ~/.claude`: the plugin cache keeps copies of older plugin versions, and an old script writes vault folders under outdated project names.

The knowledge refresh scans the concepts and insights directories, matches each knowledge file to projects via membership/source-projects, and writes a `## Knowledge` section with one-line entries to each relevant project's MEMORY.md. The next CC session in any of those projects will see the knowledge entries in its context.

### Step 3.5: Trigger Sync

Step 3.4 runs the full sync (changed memories, MOC, knowledge indexes). Recommend `/memory:sync` only when that run failed or was skipped.

## Rules

- Memory file modifications (merge, compress, status change) MUST use `sed`/`awk` via Bash. CC restricts Write/Edit to the current project scope, but memory files live across all project directories under `~/.claude/projects/`.
- Concept files CAN use Write/Edit since they live in the Obsidian vault output directory.
- Delete memories that are no longer valid. The Obsidian sync preserves historical copies, so no information is lost. Do not keep dead memories with status flags.
- Contradictions require user input. Never auto-resolve contradictions.
- Duplicates can be auto-merged. The user does not need to approve each merge.
- Verbose entry compression preserves essential meaning. When in doubt, keep the original.
- All frontmatter modifications must preserve existing fields not being changed.
- After modifying any memory files, recommend running `/memory:sync` to update Obsidian.
- If invoked with a focus topic, clearly state that only a subset of the corpus was analyzed.
