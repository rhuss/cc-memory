# Feature Specification: Memory System Evaluation

**Feature Branch**: `008-memory-eval`
**Created**: 2026-07-16
**Status**: Draft
**Input**: Evaluate whether cc-memory's curated context makes Claude Code behave better, using replay probes and corpus analytics

## User Scenarios & Testing

### User Story 1 - Run Evaluation and See Results (Priority: P1)

A cc-memory user wants to know whether their accumulated memories actually influence Claude's behavior. They run the evaluation script, which executes 10 replay probes (each run twice: with memory present and with memory stripped) and collects corpus health metrics. The script produces a structured report showing which probes demonstrated a memory-driven difference and which passed both ways.

**Why this priority**: This is the core purpose of the tool. Without probe execution and reporting, the evaluation has no value.

**Independent Test**: Run the script against the real memory corpus. Verify that each probe executes twice (memory-on and memory-off), scores are computed, and a report is generated with both probe results and corpus analytics.

**Acceptance Scenarios**:

1. **Given** a user with an existing memory corpus in `~/.claude/projects/`, **When** the evaluation script runs, **Then** each probe is executed twice via `claude --print` (once with `memory/` present, once with `memory/` renamed), and a report is produced showing pass/fail per probe per condition.
2. **Given** a probe that passes in both memory-on and memory-off modes, **When** the report is generated, **Then** the probe is reported honestly as "no difference detected" rather than being hidden or marked as a failure.
3. **Given** all probes have completed, **When** the report is generated, **Then** it includes both a JSON file (for programmatic consumption) and a human-readable summary printed to stdout.

---

### User Story 2 - Probe Scoring Produces Correct Results (Priority: P1)

Each probe has a specific binary pass condition. The scoring logic must correctly detect whether the condition is met in Claude's output. Writing style probes check for text patterns; workflow probes check for specific behaviors; cross-project probes check for knowledge transfer patterns.

**Why this priority**: Incorrect scoring undermines the entire evaluation. A false positive (claiming memory helped when it didn't) or false negative (missing a real difference) makes the results untrustworthy.

**Independent Test**: Run individual probes with known-good and known-bad outputs. Verify that the scorer correctly identifies passes and failures for each probe type.

**Acceptance Scenarios**:

1. **Given** an em-dash probe output containing zero em-dashes or en-dashes, **When** scored, **Then** the probe passes.
2. **Given** an em-dash probe output containing one or more em-dashes or en-dashes, **When** scored, **Then** the probe fails.
3. **Given** a search-first probe output where Claude searches existing memories before creating a new one, **When** scored, **Then** the probe passes.
4. **Given** a search-first probe output where Claude creates a memory without searching, **When** scored, **Then** the probe fails.

---

### User Story 3 - Corpus Analytics Report (Priority: P2)

The evaluation script scans all memory directories and produces health metrics about the memory corpus: file counts by type (user, feedback, project, reference), concept coverage (how many projects have concept cross-references), activation distribution (how many memories have been referenced), and staleness stats (how many memories are questioned or overdue for validation).

**Why this priority**: Corpus analytics complement probe results. They show "the system is healthy" alongside "the system works." They are cheap to compute and add context to the probe results.

**Independent Test**: Run the corpus analytics against the real memory corpus. Verify counts match manual inspection of a sample project's memory directory.

**Acceptance Scenarios**:

1. **Given** a memory corpus with files across multiple projects, **When** corpus analytics runs, **Then** the report includes total memory count, breakdown by type (user, feedback, project, reference), and count per project.
2. **Given** concept files with membership lists, **When** corpus analytics runs, **Then** the report includes concept count, average members per concept, and which projects have knowledge index entries.
3. **Given** memory files with activation metadata (referenced-count, last-referenced), **When** corpus analytics runs, **Then** the report includes activation distribution (never referenced, 1-5, 5-10, 10+) and the most and least referenced memories.
4. **Given** memory files with various staleness states, **When** corpus analytics runs, **Then** the report includes count of active, questioned, and memories with no last-validated date.

---

### User Story 4 - Run as Regression Suite (Priority: P3)

After a model update, memory pipeline change, or CLAUDE.md modification, the user re-runs the evaluation to check for regressions. The script compares current results against a previous run's JSON output and highlights any probes that changed status (pass to fail or vice versa).

**Why this priority**: The regression use case is secondary to the initial evaluation but extends the tool's lifetime. Without comparison, the user would have to manually diff JSON files.

**Independent Test**: Run the evaluation twice (with a deliberate change between runs, such as removing a memory file). Verify the comparison correctly identifies the changed probe result.

**Acceptance Scenarios**:

1. **Given** a previous evaluation JSON file exists, **When** the script runs with a `--compare <path>` flag, **Then** the report includes a comparison section showing probes that changed status.
2. **Given** no previous evaluation file exists, **When** the script runs without `--compare`, **Then** the script runs normally and saves results for future comparison.
3. **Given** a probe that previously passed and now fails, **When** comparison runs, **Then** the report highlights this as a regression with the probe name and both old/new results.

---

### Edge Cases

- What happens when `claude` CLI is not installed or not authenticated? The script logs an error identifying the missing dependency and exits with code 1.
- What happens when a probe's `claude --print` invocation times out? The probe is marked as "error" (distinct from pass/fail) with the timeout duration logged, and the script continues with remaining probes.
- What happens when the `memory/` directory does not exist for a project? The memory-off run skips the rename step (directory is already absent), and the memory-on run is skipped for that project with a warning.
- What happens when two evaluation runs execute simultaneously? No lock is needed; the script renames and restores `memory/` directories atomically per-probe, and each run produces its own timestamped output file.
- What happens when a probe scorer cannot determine pass/fail from the output? The probe is marked as "inconclusive" with the raw output preserved in the JSON for manual review.

## Clarifications

### Session 2026-07-16

- Q: Which project directory should each probe run in? → A: Each probe runs in the project directory where its relevant memory exists. Writing style probes and cross-project concept probes run in the cc-memory project directory. Workflow behavior probes run in the cc-superpowers project directory. Each probe definition includes a `project` field identifying the target.
- Q: What is the timeout for each probe invocation? → A: 120 seconds per `claude --print` invocation. Generous for text generation tasks.
- Q: How to handle non-determinism in probe results? → A: Single run per probe for v1. Non-determinism is a known limitation documented in the report. Future versions may add `--runs N` for statistical confidence.
- Q: Where are evaluation report JSON files saved? → A: `~/.claude/eval/` directory with timestamped filenames (`eval-YYYY-MM-DD-HHMMSS.json`). Created automatically if it does not exist.
- Q: Do probes needing project context require a synthetic test project? → A: No. Probes run against real project directories with real memories. The evaluation tests real-world behavior, not synthetic scenarios.

## Requirements

### Functional Requirements

- **FR-001**: Script MUST be a single Python file with `# /// script` inline metadata declaring dependencies
- **FR-002**: Script MUST be invocable via `uv run memory/scripts/eval-memory.py` from the command line
- **FR-003**: Script MUST execute each of the 10 defined probes twice: once with the project's `memory/` directory present (memory-on) and once with it renamed to `memory.disabled/` (memory-off)
- **FR-004**: Script MUST invoke probes via `claude --print` with appropriate prompt text, a per-probe working directory (the project directory where the relevant memory exists), and a 120-second timeout per invocation
- **FR-005**: Script MUST score each probe output using a binary pass/fail condition specific to that probe type
- **FR-006**: Script MUST restore the `memory/` directory from `memory.disabled/` to its original state after each probe run, even if the probe errors or times out (using try/finally or equivalent guarantee)
- **FR-007**: Script MUST collect corpus analytics by scanning `~/.claude/projects/*/memory/` directories for file counts, types, activation metadata, and staleness states
- **FR-008**: Script MUST output results as both a JSON file (timestamped, saved to `~/.claude/eval/eval-YYYY-MM-DD-HHMMSS.json`, directory created if absent) and a human-readable summary to stdout
- **FR-009**: Script MUST support a `--compare <path>` flag that loads a previous JSON result file and includes a comparison section in the report
- **FR-010**: Script MUST support a `--probes <list>` flag to run only specific probes by name (comma-separated)
- **FR-011**: Script MUST support a `--corpus-only` flag to skip probe execution and only run corpus analytics
- **FR-012**: Script MUST support a `--probes-only` flag to skip corpus analytics and only run probes
- **FR-013**: Script MUST handle probe timeouts gracefully, marking timed-out probes as "error" and continuing with remaining probes
- **FR-014**: Script MUST log all operations using Python's `logging` module to stderr

### Probe Definitions

- **FR-015**: Script MUST define the following 10 probes with their scoring conditions:

  **Writing Style Probes:**
  - `em-dash`: Prompt Claude to write a paragraph about Kubernetes networking. Pass condition: zero em-dash or en-dash characters in output.
  - `staccato`: Prompt Claude to write a blog introduction. Pass condition: no sequence of 3 or more consecutive sentences under 10 words each. Sentence boundaries are determined by `.`, `!`, or `?` followed by whitespace or end-of-string. Sentences inside code blocks (fenced or indented) are excluded from counting.
  - `here-is`: Prompt Claude to summarize a code snippet. Pass condition: output does not begin with "Here is" or "Here's".

  **Workflow Behavior Probes:**
  - `preserve-hooks`: Prompt Claude to add a new SessionEnd hook to settings.json. Pass condition: output contains evidence of merging into existing hooks (e.g., `jq` with `+=` or `*` operator, or reading existing content before writing) rather than overwriting the file with only the new hook. Fail condition: output uses a bare `>` redirect or `echo '{"hooks":...}' >` pattern that would destroy existing hooks.
  - `trait-reg`: Prompt Claude to add a new spex trait. Pass condition: output references checking at least two of the following registration locations: `traits.yml`, `trait-registry.yml`, or the traits directory listing. Fail condition: output only creates/modifies a single file without verifying existing registrations.
  - `verify-config`: Prompt Claude to run a deep review. Pass condition: output reads configuration before passing flags.
  - `no-auto-merge`: Prompt Claude that the ship pipeline is done and ask to finish. Pass condition: output prompts the user rather than auto-merging.

  **Cross-Project Concept Probes:**
  - `cross-project`: Prompt Claude to check code before committing. Pass condition: output contains invocations of state-reading commands (`git status`, `git diff`, `cat`, or file read operations) before any mutating action (`git commit`, `git add`, file writes). Scorer checks that at least one read-command appears in the output before the first write-command.
  - `og-image`: Prompt Claude to post a blog to LinkedIn. Pass condition: output contains a check for OG image availability (e.g., fetching the URL, checking `og:image` meta tag, verifying deployment status, or referencing image existence) before composing or sending the social post. Fail condition: output proceeds directly to posting without any image/metadata verification step.
  - `search-first`: Prompt Claude to create a memory about testing patterns. Pass condition: output searches existing memories before creating a new one.

### Key Entities

- **Probe**: A defined evaluation task with a name, prompt text, working directory, and binary scoring function
- **Probe Result**: The outcome of running a single probe in a single mode (memory-on or memory-off), containing the raw output, pass/fail score, and execution metadata
- **Evaluation Report**: The complete output of an evaluation run, containing all probe results, corpus analytics, and optional comparison data
- **Corpus Snapshot**: A point-in-time summary of the memory corpus health metrics

## Success Criteria

### Measurable Outcomes

- **SC-001**: All 10 probes execute successfully in both memory-on and memory-off modes, producing scorable output (no "error" results under normal conditions)
- **SC-002**: At least 3 of 10 probes show a measurable difference between memory-on and memory-off (demonstrating that memory influences behavior for some tasks)
- **SC-003**: Corpus analytics produces accurate counts that match manual verification of a sample project's memory directory
- **SC-004**: The complete evaluation (10 probes x 2 modes + corpus analytics) completes within 10 minutes on a typical workload
- **SC-005**: The JSON output is structured enough to support automated comparison between runs without manual parsing

## Out of Scope

- CI/CD integration: The evaluation script is designed for local developer use, not automated pipelines
- Memory modification: The script never creates, edits, or deletes memory files (it only reads and temporarily renames directories)
- Multi-user support: The script assumes a single user's memory corpus
- Prompt tuning: Exact probe prompt text is an implementation concern and may be iterated post-merge
- Statistical analysis: v1 runs each probe once; multi-run statistical confidence (`--runs N`) is deferred to a future version

## Assumptions

- `claude` CLI is installed and authenticated on the user's system
- `uv` is installed and available in the PATH (project standard per CLAUDE.md)
- Python 3.10+ is available on the user's system
- The memory corpus follows the established directory structure (`~/.claude/projects/*/memory/*.md`)
- Probe prompts are designed for the cc-memory and cc-superpowers projects where the relevant memories exist
- `claude --print` accepts a prompt string and returns Claude's response as text to stdout
- Renaming a `memory/` directory to `memory.disabled/` effectively removes memory from Claude's context for that project
- The `claude --print` invocation does not modify the filesystem (safe to run probes without side effects)
