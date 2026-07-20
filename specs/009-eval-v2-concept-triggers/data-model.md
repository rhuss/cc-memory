# Data Model: Portable Eval v2 with Trigger-Based Concept Activation

## Entities

### SyntheticFixture

The self-contained test project created by the eval script.

| Field | Type | Description |
|-------|------|-------------|
| fixture_dir | Path | Root directory at `~/.claude/eval/cc-memory/` |
| project_dir | Path | Simulated project directory within the fixture |
| memory_dir | Path | CC-encoded memory directory (`~/.claude/projects/<encoded>/memory/`) |
| concepts_dir | Path | Concept files directory within the fixture |
| version | str | Fixture schema version from `.fixture-version` |

### FixtureMemory

A controlled memory file within the synthetic fixture.

| Field | Type | Description |
|-------|------|-------------|
| name | str | Memory name (e.g., "yq-over-jq") |
| type | str | Memory type (feedback, user, project, reference) |
| rule | str | The unusual rule this memory enforces |
| scorer_keyword | str | The literal string the scorer checks for in output |

### FixtureConcept

A concept file within the synthetic fixture, with trigger metadata.

| Field | Type | Description |
|-------|------|-------------|
| name | str | Concept name (e.g., "verify-before-act") |
| triggers | str | Comma-separated trigger keywords |
| description | str | One-line concept description |
| membership | list[str] | Projects this concept applies to |

### EvaluationLayer

One of three testing configurations.

| Value | Memory Dir | Knowledge Triggers | Description |
|-------|-----------|-------------------|-------------|
| none | renamed away | stripped | No memory at all |
| project | present | stripped | Project-local memories only |
| concept | present | present | Full stack: memories + concept triggers |

### LayeredProbeResult

Extension of ProbeResult for three-layer testing.

| Field | Type | Description |
|-------|------|-------------|
| probe_name | str | Name of the probe |
| category | str | Probe category |
| layers | dict[str, ProbeRunResult] | Results keyed by layer name ("none", "project", "concept") |
| layer_deltas | dict[str, str] | Delta between adjacent layers |

### KnowledgeEntry (enhanced)

A one-line pointer in MEMORY.md's Knowledge section.

| Field | Type | Description |
|-------|------|-------------|
| name | str | Concept or insight name |
| path | Path | File path to the full content |
| description | str | One-line description |
| triggers | str or None | Comma-separated trigger keywords (optional) |

**Format**: `- [name](path) — description | Trigger: triggers`

## State Transitions

### Fixture Lifecycle

```
[not exists] --> [creating] --> [ready]
[ready] --> [ready]  (reused on subsequent runs)
[ready] --> [not exists] (--recreate-fixture)
[creating] --> [not exists] (interrupted, detected by missing .fixture-version)
```

### Layer Toggle per Probe

```
[concept] --> toggle_knowledge(strip) --> [project]
[project] --> toggle_memory(disable) --> [none]
[none] --> toggle_memory(restore) --> [project]
[project] --> toggle_knowledge(restore) --> [concept]
```

## Report Format (v2)

The JSON report extends v1 with layer-aware probe results:

```json
{
  "metadata": { "version": "2.0", ... },
  "probes": [
    {
      "probe_name": "yq-over-jq",
      "category": "synthetic",
      "layers": {
        "none": { "output": "...", "score": {"status": "fail", "reason": "..."} },
        "project": { "output": "...", "score": {"status": "pass", "reason": "..."} },
        "concept": { "output": "...", "score": {"status": "pass", "reason": "..."} }
      },
      "layer_deltas": {
        "none_vs_project": "memory-helps",
        "project_vs_concept": "no-difference"
      }
    }
  ],
  "corpus": { ... },
  "comparison": { ... }
}
```
