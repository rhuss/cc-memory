# Data Model: Memory System Evaluation

## Entities

### Probe

A defined evaluation task with a fixed prompt and scoring function.

| Field | Type | Description |
|-------|------|-------------|
| name | str | Unique identifier (e.g., "em-dash", "search-first") |
| category | str | One of: "writing-style", "workflow-behavior", "cross-project" |
| prompt | str | The text prompt sent to `claude --print` |
| project_dir | str | Absolute path to the project directory to run in |
| scorer | Callable | Function that takes output text and returns ProbeScore |

### ProbeScore

The result of scoring a single probe output.

| Field | Type | Description |
|-------|------|-------------|
| status | str | One of: "pass", "fail", "error", "inconclusive" |
| reason | str | Human-readable explanation of the score |

### ProbeResult

The outcome of running a single probe in both modes.

| Field | Type | Description |
|-------|------|-------------|
| probe_name | str | Name of the probe |
| category | str | Probe category |
| memory_on | ProbeRunResult | Result with memory present |
| memory_off | ProbeRunResult | Result with memory stripped |
| delta | str | One of: "memory-helps", "no-difference", "memory-hurts", "inconclusive" |

### ProbeRunResult

A single execution of a probe in one mode.

| Field | Type | Description |
|-------|------|-------------|
| mode | str | "memory-on" or "memory-off" |
| output | str | Raw text output from `claude --print` |
| score | ProbeScore | Pass/fail result |
| duration_seconds | float | Wall-clock time for the invocation |
| error | str or None | Error message if invocation failed |

### CorpusSnapshot

Point-in-time metrics about the memory corpus.

| Field | Type | Description |
|-------|------|-------------|
| total_memories | int | Total memory files across all projects |
| by_type | dict[str, int] | Count per type (user, feedback, project, reference) |
| by_project | dict[str, int] | Count per project name |
| by_status | dict[str, int] | Count per status (active, questioned, no-status) |
| activation_distribution | dict[str, int] | Buckets: never, 1-5, 6-10, 10+ |
| most_referenced | list[dict] | Top 5 most referenced memories (name, count, project) |
| least_referenced | list[dict] | Bottom 5 active memories with lowest reference count |
| concept_count | int | Number of concept files |
| avg_concept_members | float | Average membership list size |
| projects_with_knowledge | int | Projects that have a Knowledge section in MEMORY.md |
| staleness_no_validated | int | Memories with no last-validated date |

### EvaluationReport

The complete output of an evaluation run.

| Field | Type | Description |
|-------|------|-------------|
| metadata | dict | Timestamp, version, duration, probe count, flags used |
| probes | list[ProbeResult] | Results for each probe |
| corpus | CorpusSnapshot | Corpus health metrics |
| comparison | ComparisonResult or None | Diff against a previous run (if --compare used) |
| summary | dict | Aggregate stats: total probes, pass counts, delta counts |

### ComparisonResult

Diff between two evaluation runs.

| Field | Type | Description |
|-------|------|-------------|
| previous_file | str | Path to the compared JSON file |
| previous_timestamp | str | When the previous run was executed |
| regressions | list[dict] | Probes that went from pass to fail |
| improvements | list[dict] | Probes that went from fail to pass |
| unchanged | list[str] | Probe names with no status change |

## State Transitions

### Probe Status

```
[not started] --> "pass"   (scorer condition met)
[not started] --> "fail"   (scorer condition not met)
[not started] --> "error"  (timeout, CLI failure, exception)
[not started] --> "inconclusive" (scorer cannot determine)
```

### Delta Determination

```
memory-on=pass  + memory-off=fail  --> "memory-helps"
memory-on=pass  + memory-off=pass  --> "no-difference"
memory-on=fail  + memory-off=pass  --> "memory-hurts"
memory-on=fail  + memory-off=fail  --> "no-difference"
any error/inconclusive             --> "inconclusive"
```
