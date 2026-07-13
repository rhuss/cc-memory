# Research: Python Sync Script Rewrite

## R1: YAML Library Choice

**Decision**: PyYAML (`pyyaml`)

**Rationale**: The script transforms frontmatter (adds/modifies fields) rather than preserving it verbatim. PyYAML's `safe_load()`/`dump()` is sufficient. Round-trip comment preservation is not needed since the synced files in Obsidian are generated output, not hand-edited source files. The source memory files are modified in-place for activation/staleness updates, but those operations only change specific field values, which PyYAML handles correctly.

**Alternatives considered**:
- `ruamel.yaml`: Round-trip preservation of comments and formatting. Overkill for this use case and adds a heavier dependency. Would matter if we were editing files users hand-craft, but memory files are machine-generated.
- Standard library only (regex): Fragile, the exact problem we're solving. Rejected.

## R2: File Lock Mechanism

**Decision**: mkdir-based lock (same as bash version)

**Rationale**: `os.mkdir()` is atomic on POSIX systems. The bash script already uses this approach successfully. The only failure mode (stale lock from crashed process) is handled by mtime-based staleness detection with configurable timeout (60s default). No additional dependency needed.

**Alternatives considered**:
- `fcntl.flock()`: POSIX-only, doesn't work across NFS (though that's not a concern here). Requires a file descriptor, slightly more complex API.
- `filelock` package: External dependency for a simple use case. Adds pip dependency for a problem already solved.
- `portalocker`: Cross-platform but overkill for a macOS/Linux-only script.

## R3: Inline Script Metadata Format

**Decision**: PEP 723 `# /// script` metadata block

**Rationale**: `uv run` supports PEP 723 inline metadata, which declares dependencies directly in the script file. This eliminates the need for `pyproject.toml`, `requirements.txt`, or any install step. `uv` creates a cached virtual environment transparently on first run.

**Format**:
```python
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
```

## R4: Logging Strategy

**Decision**: Python `logging` module with manual daily file rotation

**Rationale**: `TimedRotatingFileHandler` rotates based on time but doesn't match the bash behavior of one file per day named `memory-sync-YYYY-MM-DD.log`. Instead, use a plain `FileHandler` with the date-stamped filename (matching the bash pattern), and clean up old files at startup using `pathlib.Path.glob()` + mtime comparison.

**Alternatives considered**:
- `TimedRotatingFileHandler`: Different naming pattern (appends date suffix). Would require custom namer/rotator to match existing log format.
- `RotatingFileHandler`: Size-based, not time-based. Wrong model.

## R5: Test Strategy

**Decision**: pytest with importlib-based module import and tmpdir fixtures

**Rationale**: The script is a single file, not a package. Import it as a module using `importlib.util.spec_from_file_location()`. Test fixtures create temporary directory trees mimicking the `~/.claude/projects/*/memory/` structure. Each test function gets an isolated filesystem.

**Key test areas**:
1. `parse_memory_file()` / `write_memory_file()` round-trip
2. `transform_frontmatter()` field addition and preservation
3. `extract_project_name()` path decoding
4. `check_staleness()` age-based flagging
5. Phase isolation (one phase raises, others still run)
6. Lock acquisition and stale lock cleanup
7. `inject_wikilinks()` with mock vault directory
