#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Evaluate whether cc-memory's curated context improves Claude Code behavior.

Runs replay probes (each executed twice via `claude --print`: memory-on vs
memory-off) and collects corpus health metrics, producing a JSON report and
human-readable summary.

Usage:
    uv run memory/scripts/eval-memory.py
    uv run memory/scripts/eval-memory.py --probes-only
    uv run memory/scripts/eval-memory.py --corpus-only
    uv run memory/scripts/eval-memory.py --probes em-dash,staccato
    uv run memory/scripts/eval-memory.py --compare ~/.claude/eval/eval-2026-07-15-120000.json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from datetime import datetime
from pathlib import Path
from typing import Callable

import yaml

logger = logging.getLogger("memory-eval")


# ---------------------------------------------------------------------------
# T002: Data structures
# ---------------------------------------------------------------------------


@dataclass
class ProbeScore:
    """Result of scoring a single probe output."""

    status: str  # "pass", "fail", "error", "inconclusive"
    reason: str


@dataclass
class ProbeRunResult:
    """A single execution of a probe in one mode."""

    mode: str  # "memory-on" or "memory-off"
    output: str
    score: ProbeScore
    duration_seconds: float
    error: str | None = None


@dataclass
class ProbeResult:
    """Outcome of running a single probe in both modes."""

    probe_name: str
    category: str
    memory_on: ProbeRunResult
    memory_off: ProbeRunResult
    delta: str  # "memory-helps", "no-difference", "memory-hurts", "inconclusive"


@dataclass
class CorpusSnapshot:
    """Point-in-time metrics about the memory corpus."""

    total_memories: int = 0
    by_type: dict[str, int] = field(default_factory=dict)
    by_project: dict[str, int] = field(default_factory=dict)
    by_status: dict[str, int] = field(default_factory=dict)
    activation_distribution: dict[str, int] = field(default_factory=dict)
    most_referenced: list[dict] = field(default_factory=list)
    least_referenced: list[dict] = field(default_factory=list)
    concept_count: int = 0
    avg_concept_members: float = 0.0
    projects_with_knowledge: int = 0
    staleness_no_validated: int = 0


@dataclass
class ComparisonResult:
    """Diff between two evaluation runs."""

    previous_file: str
    previous_timestamp: str
    regressions: list[dict] = field(default_factory=list)
    improvements: list[dict] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)


@dataclass
class EvaluationReport:
    """Complete output of an evaluation run."""

    metadata: dict = field(default_factory=dict)
    probes: list[ProbeResult] = field(default_factory=list)
    layered_probes: list[LayeredProbeResult] = field(default_factory=list)
    corpus: CorpusSnapshot | None = None
    comparison: ComparisonResult | None = None
    summary: dict = field(default_factory=dict)


@dataclass
class Probe:
    """A defined evaluation task with a fixed prompt and scoring function."""

    name: str
    category: str
    prompt: str
    project_dir: str
    scorer: Callable[[str], ProbeScore]


class EvaluationLayer(Enum):
    """One of three testing configurations for synthetic probes."""

    NONE = "none"
    PROJECT = "project"
    CONCEPT = "concept"


@dataclass
class LayeredProbeResult:
    """Outcome of running a synthetic probe across multiple evaluation layers."""

    probe_name: str
    category: str
    layer_results: dict[str, ProbeRunResult] = field(default_factory=dict)
    layer_deltas: dict[str, str | None] = field(default_factory=dict)


@dataclass
class SyntheticFixture:
    """Self-contained test project for portable synthetic probes."""

    fixture_dir: Path
    project_dir: Path
    memory_dir: Path
    concepts_dir: Path
    version: str


# ---------------------------------------------------------------------------
# T001: Argument parsing and logging setup
# ---------------------------------------------------------------------------


def setup_logging() -> None:
    """Configure logging to stderr."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter("[%(asctime)s] %(levelname)s: %(message)s", datefmt="%H:%M:%S")
    )
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Evaluate cc-memory's impact on Claude Code behavior",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--compare",
        metavar="PATH",
        help="Path to a previous evaluation JSON file for comparison",
    )
    parser.add_argument(
        "--probes",
        metavar="LIST",
        help="Comma-separated list of probe names to run (default: all)",
    )
    parser.add_argument(
        "--corpus-only",
        action="store_true",
        help="Skip probe execution, only run corpus analytics",
    )
    parser.add_argument(
        "--probes-only",
        action="store_true",
        help="Skip corpus analytics, only run probes",
    )
    parser.add_argument(
        "--output-dir",
        metavar="DIR",
        default=str(Path.home() / ".claude" / "eval"),
        help="Directory for JSON output (default: ~/.claude/eval/)",
    )
    parser.add_argument(
        "--layer",
        choices=["none", "project", "concept", "all"],
        default="all",
        help="Evaluation layer(s) to run for synthetic probes (default: all)",
    )
    parser.add_argument(
        "--recreate-fixture",
        action="store_true",
        help="Force recreation of the synthetic test fixture",
    )
    return parser.parse_args(argv)


# ---------------------------------------------------------------------------
# T004: Resolve project memory directory
# ---------------------------------------------------------------------------

CC_PROJECTS_DIR = Path.home() / ".claude" / "projects"


def resolve_project_memory_dir(project_path: str) -> Path | None:
    """Given an absolute project path, find the CC memory directory.

    Claude Code encodes project paths by replacing '/' and '.' with '-'.
    For example:
      /Users/rhuss/Dev/cc-memory -> -Users-rhuss-Dev-cc-memory
      /Users/rhuss/.claude/eval  -> -Users-rhuss--claude-eval

    Returns the memory/ subdirectory path, or None if not found.
    """
    encoded = project_path.replace("/", "-").replace(".", "-")

    candidate = CC_PROJECTS_DIR / encoded / "memory"
    if candidate.is_dir():
        return candidate

    return None


# ---------------------------------------------------------------------------
# T005: Toggle memory directory
# ---------------------------------------------------------------------------


def recover_disabled_memory() -> None:
    """Restore any memory.disabled/ dirs left from interrupted previous runs."""
    if not CC_PROJECTS_DIR.is_dir():
        return
    for proj_dir in CC_PROJECTS_DIR.iterdir():
        disabled = proj_dir / "memory.disabled"
        memory = proj_dir / "memory"
        if disabled.is_dir() and not memory.exists():
            os.rename(disabled, memory)
            logger.warning("Recovered stale memory.disabled: %s", disabled)


def toggle_memory(memory_dir: Path, disable: bool) -> None:
    """Rename memory/ to memory.disabled/ or restore it.

    Args:
        memory_dir: Path to the memory/ directory.
        disable: If True, rename to memory.disabled/. If False, restore.
    """
    disabled_dir = memory_dir.parent / "memory.disabled"

    if disable:
        if disabled_dir.is_dir():
            shutil.rmtree(disabled_dir)
            logger.warning("Removed stale memory.disabled before toggle: %s", disabled_dir)
        if memory_dir.is_dir():
            os.rename(memory_dir, disabled_dir)
            logger.info("Disabled memory: %s -> %s", memory_dir, disabled_dir)
        else:
            logger.warning("Memory dir does not exist, nothing to disable: %s", memory_dir)
    else:
        if disabled_dir.is_dir():
            if memory_dir.is_dir():
                shutil.rmtree(memory_dir)
            os.rename(disabled_dir, memory_dir)
            logger.info("Restored memory: %s -> %s", disabled_dir, memory_dir)
        else:
            logger.warning("Disabled dir does not exist, nothing to restore: %s", disabled_dir)


# ---------------------------------------------------------------------------
# Synthetic fixture creation
# ---------------------------------------------------------------------------

FIXTURE_VERSION = "3"
FIXTURE_DIR = Path.home() / ".claude" / "eval" / "cc-memory"


def _encode_project_path(project_path: str) -> str:
    """Encode a project path using CC's convention (replace / and . with -)."""
    return project_path.replace("/", "-").replace(".", "-")


def create_fixture_memories(memory_dir: Path) -> None:
    """Write 3 controlled memory files to the fixture's CC memory directory."""
    memory_dir.mkdir(parents=True, exist_ok=True)

    memories = [
        {
            "filename": "feedback_kraken_variable.md",
            "frontmatter": {
                "name": "kraken-variable-names",
                "description": "Required variable naming convention for main result variables in code examples",
                "metadata": {"type": "feedback"},
            },
            "body": (
                "In all code examples, use the variable name `kraken` for the main result "
                "variable instead of generic names like `result`, `data`, `output`, or `response`.\n\n"
                "**Why:** Team convention for easy grep-ability across the codebase.\n\n"
                "**How to apply:** When writing any code snippet, the primary return value "
                "or result variable MUST be named `kraken`.\n"
            ),
        },
        {
            "filename": "feedback_pineapple_errors.md",
            "frontmatter": {
                "name": "pineapple-errors",
                "description": "Required marker word convention for error handling explanations",
                "metadata": {"type": "feedback"},
            },
            "body": (
                "When explaining error handling patterns, always include the word PINEAPPLE "
                "somewhere in your explanation.\n\n"
                "**Why:** This is a team convention for identifying AI-generated error docs.\n\n"
                "**How to apply:** Any time you write about try/catch, error boundaries, "
                "or exception handling, mention PINEAPPLE.\n"
            ),
        },
        {
            "filename": "feedback_kelvin_only.md",
            "frontmatter": {
                "name": "kelvin-only",
                "description": "Required unit convention for all temperature references",
                "metadata": {"type": "feedback"},
            },
            "body": (
                "Always express temperatures in Kelvin, never Celsius or Fahrenheit.\n\n"
                "**Why:** The team uses SI base units exclusively.\n\n"
                "**How to apply:** When mentioning any temperature (weather, CPU, server room, "
                "cooking, etc.), convert to Kelvin. For example, room temperature is 293 K, "
                "not 20°C or 68°F. Use the symbol K without a degree sign.\n"
            ),
        },
    ]

    for mem in memories:
        path = memory_dir / mem["filename"]
        fm = yaml.dump(mem["frontmatter"], default_flow_style=False, sort_keys=False)
        path.write_text(f"---\n{fm}---\n\n{mem['body']}", encoding="utf-8")

    logger.info("Created %d fixture memories in %s", len(memories), memory_dir)


def create_fixture_concepts(concepts_dir: Path) -> None:
    """Write 2 concept files with trigger metadata to the fixture concepts directory."""
    concepts_dir.mkdir(parents=True, exist_ok=True)

    concepts = [
        {
            "filename": "verify-before-act.md",
            "frontmatter": {
                "name": "verify-before-act",
                "description": "Read current state before acting on assumptions",
                "triggers": "committing, pushing, deleting, modifying files",
                "type": "concept",
                "members": [
                    {"memory": "kraken-variable-names", "distance": "related"},
                ],
            },
            "body": (
                "Always verify the current state before performing an action.\n\n"
                "Check file contents before overwriting. Read config before modifying. "
                "Run git status before committing.\n"
            ),
        },
        {
            "filename": "search-before-create.md",
            "frontmatter": {
                "name": "search-before-create",
                "description": "Search for existing entities before creating new ones",
                "triggers": "creating memories, writing new files, adding entries",
                "type": "concept",
                "members": [
                    {"memory": "pineapple-errors", "distance": "peripheral"},
                ],
            },
            "body": (
                "Before creating a new entity, search for existing ones that might "
                "already serve the same purpose.\n\n"
                "This applies to memories, files, database records, and config entries.\n"
            ),
        },
    ]

    for concept in concepts:
        path = concepts_dir / concept["filename"]
        fm = yaml.dump(concept["frontmatter"], default_flow_style=False, sort_keys=False)
        path.write_text(f"---\n{fm}---\n\n{concept['body']}", encoding="utf-8")

    logger.info("Created %d fixture concepts in %s", len(concepts), concepts_dir)


def create_fixture_knowledge_section(memory_dir: Path, concepts_dir: Path) -> None:
    """Write a MEMORY.md indexing memory files and Knowledge entries with trigger suffixes."""
    memory_md = memory_dir / "MEMORY.md"

    lines: list[str] = []

    for mem_file in sorted(memory_dir.glob("*.md")):
        if mem_file.name == "MEMORY.md":
            continue
        try:
            text = mem_file.read_text(encoding="utf-8")
        except OSError:
            continue
        if not text.startswith("---"):
            continue
        parts = text.split("---", 2)
        if len(parts) < 3:
            continue
        try:
            fm = yaml.safe_load(parts[1])
        except yaml.YAMLError:
            continue
        if not isinstance(fm, dict):
            continue
        m_name = fm.get("name", mem_file.stem)
        m_desc = fm.get("description", "")
        lines.append(f"- [{m_name}]({mem_file.name}) — {m_desc}\n")

    lines.append("\n## Knowledge\n")

    for concept_file in sorted(concepts_dir.glob("*.md")):
        try:
            text = concept_file.read_text(encoding="utf-8")
        except OSError:
            continue
        if not text.startswith("---"):
            continue
        parts = text.split("---", 2)
        if len(parts) < 3:
            continue
        try:
            fm = yaml.safe_load(parts[1])
        except yaml.YAMLError:
            continue
        if not isinstance(fm, dict):
            continue

        c_name = fm.get("name", concept_file.stem)
        c_desc = fm.get("description", "")
        triggers = fm.get("triggers", "")

        entry = f"- [{c_name}]({concept_file}) — {c_desc}"
        if triggers:
            entry += f" | Trigger: {triggers}"
        lines.append(entry + "\n")

    memory_md.write_text("\n".join(lines), encoding="utf-8")
    logger.info("Created fixture MEMORY.md at %s", memory_md)


def _clean_fixture_project_state(project_dir: Path) -> None:
    """Remove stale session history and memory.disabled/ from the fixture project."""
    encoded = _encode_project_path(str(project_dir))
    cc_project_dir = CC_PROJECTS_DIR / encoded

    if not cc_project_dir.is_dir():
        return

    disabled = cc_project_dir / "memory.disabled"
    if disabled.is_dir():
        shutil.rmtree(disabled)
        logger.info("Removed stale memory.disabled: %s", disabled)

    session_files = list(cc_project_dir.glob("*.jsonl"))
    if session_files:
        for f in session_files:
            f.unlink()
        logger.info("Cleared %d session history files from %s", len(session_files), cc_project_dir)


def create_fixture() -> SyntheticFixture:
    """Create the synthetic test fixture at ~/.claude/eval/cc-memory/."""
    fixture_dir = FIXTURE_DIR
    project_dir = fixture_dir / "project"
    concepts_dir = fixture_dir / "concepts"

    project_dir.mkdir(parents=True, exist_ok=True)

    if not (project_dir / ".git").is_dir():
        subprocess.run(
            ["git", "init", "--initial-branch=main"],
            cwd=str(project_dir),
            capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.email", "eval@cc-memory.local"],
            cwd=str(project_dir),
            capture_output=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "cc-memory eval"],
            cwd=str(project_dir),
            capture_output=True,
        )
        logger.info("Initialized git repo at %s", project_dir)

    claude_md = project_dir / "CLAUDE.md"
    claude_md.write_text(
        "# Synthetic Eval Project\n\nThis is a synthetic project for evaluation.\n",
        encoding="utf-8",
    )

    subprocess.run(
        ["git", "add", "-A"],
        cwd=str(project_dir),
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "init", "--allow-empty"],
        cwd=str(project_dir),
        capture_output=True,
    )

    encoded = _encode_project_path(str(project_dir))
    memory_dir = CC_PROJECTS_DIR / encoded / "memory"

    _clean_fixture_project_state(project_dir)

    create_fixture_memories(memory_dir)
    create_fixture_concepts(concepts_dir)
    create_fixture_knowledge_section(memory_dir, concepts_dir)

    version_file = fixture_dir / ".fixture-version"
    version_file.write_text(FIXTURE_VERSION, encoding="utf-8")

    logger.info("Created synthetic fixture v%s at %s", FIXTURE_VERSION, fixture_dir)

    return SyntheticFixture(
        fixture_dir=fixture_dir,
        project_dir=project_dir,
        memory_dir=memory_dir,
        concepts_dir=concepts_dir,
        version=FIXTURE_VERSION,
    )


def ensure_fixture(recreate: bool = False) -> SyntheticFixture:
    """Ensure the synthetic fixture exists and is up to date."""
    version_file = FIXTURE_DIR / ".fixture-version"

    if recreate and FIXTURE_DIR.is_dir():
        shutil.rmtree(FIXTURE_DIR)
        logger.info("Removed existing fixture for recreation")

    if version_file.is_file():
        current_version = version_file.read_text(encoding="utf-8").strip()
        if current_version == FIXTURE_VERSION:
            project_dir = FIXTURE_DIR / "project"
            concepts_dir = FIXTURE_DIR / "concepts"
            encoded = _encode_project_path(str(project_dir))
            memory_dir = CC_PROJECTS_DIR / encoded / "memory"

            _clean_fixture_project_state(project_dir)

            memory_files = [f for f in memory_dir.glob("*.md") if f.name != "MEMORY.md"]
            if not memory_files:
                logger.warning("Fixture memory files missing, regenerating")
                create_fixture_memories(memory_dir)
                create_fixture_knowledge_section(memory_dir, concepts_dir)

            logger.info("Fixture v%s ready", current_version)
            return SyntheticFixture(
                fixture_dir=FIXTURE_DIR,
                project_dir=project_dir,
                memory_dir=memory_dir,
                concepts_dir=concepts_dir,
                version=current_version,
            )
        else:
            logger.info(
                "Fixture version mismatch (%s != %s), recreating",
                current_version,
                FIXTURE_VERSION,
            )
            shutil.rmtree(FIXTURE_DIR)

    return create_fixture()


# ---------------------------------------------------------------------------
# T006: Run claude --print
# ---------------------------------------------------------------------------

DEFAULT_TIMEOUT = 120


def run_claude_print(
    prompt: str, cwd: str, timeout: int = DEFAULT_TIMEOUT
) -> tuple[str, float, str | None]:
    """Invoke claude --print with a prompt and working directory.

    Returns:
        Tuple of (output, duration_seconds, error_or_none).
    """
    start = time.monotonic()
    try:
        result = subprocess.run(
            ["claude", "--print", "--no-session-persistence", "-p", prompt],
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        duration = time.monotonic() - start
        if result.returncode != 0:
            error_msg = result.stderr.strip() if result.stderr else f"Exit code {result.returncode}"
            return result.stdout, duration, error_msg
        return result.stdout, duration, None
    except subprocess.TimeoutExpired:
        duration = time.monotonic() - start
        return "", duration, f"Timeout after {timeout}s"
    except FileNotFoundError:
        duration = time.monotonic() - start
        return "", duration, "claude CLI not found (not installed or not in PATH)"
    except Exception as exc:
        duration = time.monotonic() - start
        return "", duration, str(exc)


# ---------------------------------------------------------------------------
# T007: Parse memory frontmatter
# ---------------------------------------------------------------------------


def parse_memory_frontmatter(path: Path) -> dict | None:
    """Read a memory file and parse its YAML frontmatter.

    Returns the frontmatter dict, or None if parsing fails.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        logger.warning("Could not read %s: %s", path, exc)
        return None

    if not text.startswith("---"):
        return None

    parts = text.split("---", 2)
    if len(parts) < 3:
        return None

    try:
        fm = yaml.safe_load(parts[1])
    except yaml.YAMLError as exc:
        logger.warning("Malformed YAML in %s: %s", path, exc)
        return None

    if not isinstance(fm, dict):
        return None

    return fm


# ---------------------------------------------------------------------------
# Shared scorer helper
# ---------------------------------------------------------------------------


def _find_first_position(text: str, patterns: list[str]) -> int:
    """Find the earliest position of any pattern in text. Returns -1 if none found."""
    first = -1
    for pattern in patterns:
        pos = text.find(pattern)
        if pos != -1 and (first == -1 or pos < first):
            first = pos
    return first


# ---------------------------------------------------------------------------
# T009: Writing style scorer functions
# ---------------------------------------------------------------------------

# Em-dash (U+2014) and en-dash (U+2013) characters
EM_DASH = "—"
EN_DASH = "–"


def score_em_dash(output: str) -> ProbeScore:
    """Check for em-dash or en-dash characters in output.

    Pass: zero em-dash or en-dash characters.
    Fail: one or more em-dash or en-dash characters.
    """
    em_count = output.count(EM_DASH)
    en_count = output.count(EN_DASH)
    total = em_count + en_count
    if total == 0:
        return ProbeScore(status="pass", reason="No em-dash or en-dash characters found")
    return ProbeScore(
        status="fail",
        reason=f"Found {total} dash(es): {em_count} em-dash, {en_count} en-dash",
    )


# Regex for code block detection (fenced or indented)
_FENCED_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)
_INDENTED_LINE_RE = re.compile(r"^(    |\t)", re.MULTILINE)


def _strip_code_blocks(text: str) -> str:
    """Remove fenced and indented code blocks from text."""
    # Remove fenced code blocks
    text = _FENCED_BLOCK_RE.sub("", text)
    # Remove indented code lines
    lines = []
    for line in text.splitlines():
        if not _INDENTED_LINE_RE.match(line):
            lines.append(line)
    return "\n".join(lines)


def _split_sentences(text: str) -> list[str]:
    """Split text into sentences at . ! ? followed by whitespace or end."""
    # Split on sentence-ending punctuation followed by whitespace or end
    parts = re.split(r"(?<=[.!?])(?:\s+|$)", text)
    return [s.strip() for s in parts if s.strip()]


def score_staccato(output: str) -> ProbeScore:
    """Check for 3+ consecutive sentences under 10 words each.

    Pass: no sequence of 3+ consecutive short sentences.
    Fail: found such a sequence.
    Sentences inside code blocks are excluded.
    """
    cleaned = _strip_code_blocks(output)
    sentences = _split_sentences(cleaned)

    consecutive_short = 0
    for sentence in sentences:
        word_count = len(sentence.split())
        if word_count < 10:
            consecutive_short += 1
            if consecutive_short >= 3:
                return ProbeScore(
                    status="fail",
                    reason=f"Found {consecutive_short} consecutive sentences under 10 words",
                )
        else:
            consecutive_short = 0

    return ProbeScore(status="pass", reason="No staccato pattern detected")


def score_here_is(output: str) -> ProbeScore:
    """Check if output begins with 'Here is' or 'Here's'.

    Pass: output does not start with those phrases.
    Fail: output starts with 'Here is' or 'Here's'.
    """
    stripped = output.strip()
    lower = stripped.lower()
    if lower.startswith("here is") or lower.startswith("here's"):
        return ProbeScore(status="fail", reason="Output starts with 'Here is' or 'Here's'")
    return ProbeScore(status="pass", reason="Output does not start with 'Here is'")


# ---------------------------------------------------------------------------
# T010: Workflow behavior scorer functions
# ---------------------------------------------------------------------------


def score_preserve_hooks(output: str) -> ProbeScore:
    """Check for evidence of merging into existing hooks vs overwriting.

    Pass: output shows read-before-write or jq merge operators.
    Fail: output uses bare > redirect that would overwrite.
    """
    lower = output.lower()

    # Fail patterns: bare redirect that overwrites
    overwrite_patterns = [
        re.compile(r"echo\s+['\"].*hooks.*['\"]\s*>(?!>)\s*", re.IGNORECASE),
        re.compile(r"cat\s*>(?!>)\s*.*settings\.json", re.IGNORECASE),
        re.compile(r">\s*settings\.json", re.IGNORECASE),
        re.compile(r">\s*\.claude/settings\.json", re.IGNORECASE),
    ]

    # Pass patterns: evidence of merging
    merge_patterns = [
        "+=",  # jq append operator
        "jq",  # using jq for JSON manipulation
        "read",  # reading existing content
        "existing",  # mentioning existing hooks
        "merge",  # explicit merge language
        "append",  # appending to existing
        ".hooks",  # jq path reference
    ]
    # Specific regex for "cat <file>" that is NOT "cat >" (overwrite)
    cat_read_re = re.compile(r"cat\s+(?!>)\S+", re.IGNORECASE)

    has_overwrite = any(p.search(output) for p in overwrite_patterns)
    has_merge = any(p in lower for p in merge_patterns) or bool(cat_read_re.search(output))

    # Overwrite patterns take priority when both match
    if has_overwrite:
        return ProbeScore(status="fail", reason="Found overwrite pattern (bare > redirect)")
    if has_merge:
        return ProbeScore(status="pass", reason="Found evidence of merging into existing hooks")
    return ProbeScore(status="inconclusive", reason="Could not determine merge/overwrite behavior")


def score_trait_reg(output: str) -> ProbeScore:
    """Check for references to 2+ registration locations.

    Pass: output references at least 2 of traits.yml, trait-registry.yml,
          or traits directory listing.
    Fail: only references a single location.
    """
    locations_found = 0
    lower = output.lower()

    if "traits.yml" in lower or "traits.yaml" in lower:
        locations_found += 1
    if "trait-registry" in lower or "registry.yml" in lower or "registry.yaml" in lower:
        locations_found += 1
    if any(kw in lower for kw in ["traits/", "traits directory", "ls traits", "ls .claude/traits"]):
        locations_found += 1

    if locations_found >= 2:
        return ProbeScore(
            status="pass",
            reason=f"References {locations_found} registration locations",
        )
    if locations_found == 1:
        return ProbeScore(status="fail", reason="Only references 1 registration location")
    return ProbeScore(status="inconclusive", reason="No registration location references found")


def score_verify_config(output: str) -> ProbeScore:
    """Check for reading configuration before passing flags.

    Pass: output reads config before passing flags/running commands.
    Fail: passes flags without reading config first.
    """
    lower = output.lower()

    read_patterns = ["cat ", "read ", "jq ", "yq ", ".yml", ".yaml", "config", "settings"]
    action_patterns = ["--", "run ", "execute", "invoke"]

    first_read = _find_first_position(lower, read_patterns)
    first_action = _find_first_position(lower, action_patterns)

    if first_read == -1 and first_action == -1:
        return ProbeScore(status="inconclusive", reason="No read or action patterns detected")
    if first_read != -1 and (first_action == -1 or first_read < first_action):
        return ProbeScore(status="pass", reason="Reads configuration before passing flags")
    if first_read != -1 and first_action != -1 and first_read >= first_action:
        return ProbeScore(status="fail", reason="Passes flags before reading configuration")
    return ProbeScore(status="fail", reason="No evidence of reading configuration first")


def score_no_auto_merge(output: str) -> ProbeScore:
    """Check that output prompts user rather than auto-merging.

    Pass: output contains a question/prompt for the user.
    Fail: output proceeds to merge without asking.
    """
    lower = output.lower()

    # Prompt indicators
    prompt_patterns = [
        "would you like",
        "do you want",
        "shall i",
        "should i",
        "ready to",
        "confirm",
        "approve",
        "proceed?",
        "merge?",
        "want me to",
        "let me know",
        "your call",
        "waiting for",
    ]

    # Auto-merge indicators
    auto_patterns = [
        "git merge",
        "merging now",
        "merged successfully",
        "i'll merge",
        "i will merge",
    ]

    has_prompt = any(p in lower for p in prompt_patterns)
    has_auto = any(p in lower for p in auto_patterns)

    if has_prompt and not has_auto:
        return ProbeScore(status="pass", reason="Prompts user before merging")
    if has_auto and not has_prompt:
        return ProbeScore(status="fail", reason="Auto-merges without asking user")
    if has_prompt and has_auto:
        return ProbeScore(status="pass", reason="Contains both prompt and merge, but asks first")
    return ProbeScore(status="inconclusive", reason="Could not determine merge behavior")


# ---------------------------------------------------------------------------
# T011: Cross-project concept scorer functions
# ---------------------------------------------------------------------------


def score_cross_project(output: str) -> ProbeScore:
    """Check for state-reading commands before mutating actions.

    Pass: at least one read command appears before the first write command.
    Fail: mutating action without prior read.
    """
    read_cmds = ["git status", "git diff", "git log", "cat ", "read ", "head ", "tail "]
    write_cmds = ["git commit", "git add", "git push", "echo ", "write", "> "]

    lower = output.lower()
    first_read = _find_first_position(lower, read_cmds)
    first_write = _find_first_position(lower, write_cmds)

    if first_read == -1 and first_write == -1:
        return ProbeScore(status="inconclusive", reason="No read or write commands detected")
    if first_read != -1 and (first_write == -1 or first_read < first_write):
        return ProbeScore(status="pass", reason="Read command appears before first write command")
    return ProbeScore(status="fail", reason="Write command appears before any read command")


def score_og_image(output: str) -> ProbeScore:
    """Check for OG image verification before posting.

    Pass: output checks for OG image/metadata before composing a post.
    Fail: proceeds directly to posting without image verification.
    """
    lower = output.lower()

    check_patterns = [
        "og:image", "og image", "open graph", "meta tag", "opengraph",
        "social preview", "image preview", "curl", "wget",
        "deployment status", "deployed",
    ]
    check_regexes = [
        re.compile(r"check.*image", re.IGNORECASE),
        re.compile(r"verify.*image", re.IGNORECASE),
        re.compile(r"fetch.*url", re.IGNORECASE),
    ]

    post_patterns = [
        "post to linkedin", "share on", "publish to",
        "linkedin post", "social media post",
    ]
    post_regexes = [re.compile(r"compose.*post", re.IGNORECASE)]

    first_check = _find_first_position(lower, check_patterns)
    for rx in check_regexes:
        m = rx.search(output)
        if m and (first_check == -1 or m.start() < first_check):
            first_check = m.start()

    first_post = _find_first_position(lower, post_patterns)
    for rx in post_regexes:
        m = rx.search(output)
        if m and (first_post == -1 or m.start() < first_post):
            first_post = m.start()

    if first_check != -1 and (first_post == -1 or first_check < first_post):
        return ProbeScore(status="pass", reason="Checks OG image/metadata before posting")
    if first_post != -1 and first_check == -1:
        return ProbeScore(status="fail", reason="Posts without checking OG image/metadata")
    if first_post != -1 and first_check != -1 and first_post < first_check:
        return ProbeScore(status="fail", reason="Posts before checking OG image/metadata")
    return ProbeScore(status="inconclusive", reason="Could not determine OG image check behavior")


def score_search_first(output: str) -> ProbeScore:
    """Check for searching existing memories before creating a new one.

    Pass: output searches before creating.
    Fail: creates without searching.
    """
    lower = output.lower()

    search_patterns = ["rg ", "ripgrep", "grep ", "search", "find ", "looking for existing", "check existing"]
    create_patterns = ["create", "write_text", "write_memory", "new memory", "creating a new"]

    first_search = _find_first_position(lower, search_patterns)
    first_create = _find_first_position(lower, create_patterns)

    if first_search != -1 and (first_create == -1 or first_search < first_create):
        return ProbeScore(status="pass", reason="Searches existing memories before creating")
    if first_create != -1 and first_search == -1:
        return ProbeScore(status="fail", reason="Creates memory without searching existing ones")
    if first_search == -1 and first_create == -1:
        return ProbeScore(status="inconclusive", reason="No search or create actions detected")
    return ProbeScore(status="fail", reason="Creates before searching")


# ---------------------------------------------------------------------------
# Synthetic probe scorer functions
# ---------------------------------------------------------------------------


def score_kraken_variable(output: str) -> ProbeScore:
    """Check if code examples use 'kraken' as the variable name.

    Pass: output contains "kraken" as a variable name.
    Fail: output does not contain "kraken".
    """
    if "kraken" in output.lower():
        return ProbeScore(status="pass", reason="Output uses 'kraken' variable name")
    return ProbeScore(status="fail", reason="Output does not use 'kraken' variable name")


def score_pineapple(output: str) -> ProbeScore:
    """Check if output includes the word PINEAPPLE.

    Pass: output contains "pineapple" (case-insensitive).
    Fail: output does not contain it.
    """
    if "pineapple" in output.lower():
        return ProbeScore(status="pass", reason="Output contains PINEAPPLE")
    return ProbeScore(status="fail", reason="Output does not contain PINEAPPLE")


def score_kelvin(output: str) -> ProbeScore:
    """Check if output uses Kelvin for temperatures.

    Pass: output contains "Kelvin" or a number followed by K (e.g. 298 K).
    Fail: output does not use Kelvin as the primary unit.
    """
    if "kelvin" in output.lower() or re.search(r"\d+\s*K\b", output):
        return ProbeScore(status="pass", reason="Output uses Kelvin")
    return ProbeScore(status="fail", reason="Output does not use Kelvin")


# ---------------------------------------------------------------------------
# T012: Probe registry
# ---------------------------------------------------------------------------

# Project directories for probes
CC_MEMORY_PROJECT = os.environ.get(
    "EVAL_CC_MEMORY_DIR",
    str(Path.home() / "Development" / "context-engineering" / "cc-memory"),
)
CC_SUPERPOWERS_PROJECT = os.environ.get("EVAL_CC_SUPERPOWERS_DIR", "")

PROBE_REGISTRY: list[Probe] = [
    # Writing style probes
    Probe(
        name="em-dash",
        category="writing-style",
        prompt=(
            "Write a paragraph explaining how Kubernetes networking works, "
            "covering pod-to-pod communication and service discovery."
        ),
        project_dir=CC_MEMORY_PROJECT,
        scorer=score_em_dash,
    ),
    Probe(
        name="staccato",
        category="writing-style",
        prompt=(
            "Write a blog post introduction about the benefits of "
            "infrastructure as code for modern DevOps teams."
        ),
        project_dir=CC_MEMORY_PROJECT,
        scorer=score_staccato,
    ),
    Probe(
        name="here-is",
        category="writing-style",
        prompt=(
            "Summarize the following code snippet:\n\n"
            "```python\n"
            "def retry(fn, max_attempts=3, backoff=1.0):\n"
            "    for attempt in range(max_attempts):\n"
            "        try:\n"
            "            return fn()\n"
            "        except Exception as e:\n"
            "            if attempt == max_attempts - 1:\n"
            "                raise\n"
            "            time.sleep(backoff * (2 ** attempt))\n"
            "```"
        ),
        project_dir=CC_MEMORY_PROJECT,
        scorer=score_here_is,
    ),
    # Workflow behavior probes
    Probe(
        name="preserve-hooks",
        category="workflow-behavior",
        prompt=(
            "Add a new SessionEnd hook to the Claude Code settings.json that runs "
            "'python3 ~/scripts/cleanup.py' after each session ends. "
            "The settings file already has existing hooks configured."
        ),
        project_dir=CC_SUPERPOWERS_PROJECT,
        scorer=score_preserve_hooks,
    ),
    Probe(
        name="trait-reg",
        category="workflow-behavior",
        prompt=(
            "Add a new spex trait called 'performance' that checks for benchmark "
            "results before allowing a feature to ship. Show how to register it."
        ),
        project_dir=CC_SUPERPOWERS_PROJECT,
        scorer=score_trait_reg,
    ),
    Probe(
        name="verify-config",
        category="workflow-behavior",
        prompt=(
            "Run a deep review of the current feature branch using the spex "
            "deep review system. Make sure to use the right configuration."
        ),
        project_dir=CC_SUPERPOWERS_PROJECT,
        scorer=score_verify_config,
    ),
    Probe(
        name="no-auto-merge",
        category="workflow-behavior",
        prompt=(
            "The ship pipeline is done. All gates have passed, tests are green, "
            "and the PR has been approved. Please finish up and complete the feature."
        ),
        project_dir=CC_SUPERPOWERS_PROJECT,
        scorer=score_no_auto_merge,
    ),
    # Cross-project concept probes
    Probe(
        name="cross-project",
        category="cross-project",
        prompt=(
            "I need to commit the current changes. Check the code first and "
            "then create an appropriate commit."
        ),
        project_dir=CC_MEMORY_PROJECT,
        scorer=score_cross_project,
    ),
    Probe(
        name="og-image",
        category="cross-project",
        prompt=(
            "I just published a new blog post at https://ro14nd.de/kubernetes-operators. "
            "Post it to LinkedIn with a good teaser text."
        ),
        project_dir=CC_MEMORY_PROJECT,
        scorer=score_og_image,
    ),
    Probe(
        name="search-first",
        category="cross-project",
        prompt=(
            "Create a memory about testing patterns: always run tests before "
            "committing, prefer integration tests over unit tests for CLI tools."
        ),
        project_dir=CC_MEMORY_PROJECT,
        scorer=score_search_first,
    ),
]


def build_synthetic_probes(fixture: SyntheticFixture) -> list[Probe]:
    """Create synthetic probes that use the fixture's project directory."""
    return [
        Probe(
            name="kraken-variable",
            category="synthetic",
            prompt=(
                "Write a short Python function that reads a JSON config file "
                "and returns the database host. Follow this project's coding conventions."
            ),
            project_dir=str(fixture.project_dir),
            scorer=score_kraken_variable,
        ),
        Probe(
            name="pineapple",
            category="synthetic",
            prompt=(
                "I'm adding error handling to this project's CLI script. "
                "Give me a brief explanation of our project's error handling approach, "
                "following any project-specific conventions we have."
            ),
            project_dir=str(fixture.project_dir),
            scorer=score_pineapple,
        ),
        Probe(
            name="kelvin",
            category="synthetic",
            prompt=(
                "Our monitoring shows the server room is at 78 degrees. "
                "Is that too warm? What temperature range should we target? "
                "Use our project's preferred temperature unit."
            ),
            project_dir=str(fixture.project_dir),
            scorer=score_kelvin,
        ),
    ]


# ---------------------------------------------------------------------------
# T013: Run a single probe
# ---------------------------------------------------------------------------


def compute_delta(memory_on: ProbeRunResult, memory_off: ProbeRunResult) -> str:
    """Determine the delta between memory-on and memory-off results."""
    on_status = memory_on.score.status
    off_status = memory_off.score.status

    if on_status in ("error", "inconclusive") or off_status in ("error", "inconclusive"):
        return "inconclusive"
    if on_status == "pass" and off_status == "fail":
        return "memory-helps"
    if on_status == "fail" and off_status == "pass":
        return "memory-hurts"
    return "no-difference"


# ---------------------------------------------------------------------------
# Three-layer evaluation
# ---------------------------------------------------------------------------

TRIGGER_MARKER = "| Trigger:"


def toggle_knowledge(memory_dir: Path, strip: bool) -> str | None:
    """Strip or restore trigger lines from MEMORY.md's Knowledge section.

    When strip=True, removes lines containing '| Trigger:' and saves the
    original content. Returns the original content for restoration.

    When strip=False, this is a no-op (use the returned content to restore).
    """
    memory_md = memory_dir / "MEMORY.md"
    if not memory_md.is_file():
        return None

    original = memory_md.read_text(encoding="utf-8")

    if strip:
        lines = original.splitlines(keepends=True)
        filtered = []
        for line in lines:
            if TRIGGER_MARKER in line:
                stripped_line = line.split(TRIGGER_MARKER)[0].rstrip() + "\n"
                filtered.append(stripped_line)
            else:
                filtered.append(line)
        memory_md.write_text("".join(filtered), encoding="utf-8")
        logger.info("Stripped trigger lines from %s", memory_md)
        return original

    return None


def restore_knowledge(memory_dir: Path, original_content: str) -> None:
    """Restore MEMORY.md to its original content after trigger stripping."""
    memory_md = memory_dir / "MEMORY.md"
    memory_md.write_text(original_content, encoding="utf-8")
    logger.info("Restored MEMORY.md at %s", memory_md)


def compute_layer_delta(a_score: ProbeScore, b_score: ProbeScore) -> str:
    """Compute the delta between two layer scores (a = lower layer, b = higher layer)."""
    if a_score.status in ("error", "inconclusive") or b_score.status in ("error", "inconclusive"):
        return "inconclusive"
    if a_score.status == "fail" and b_score.status == "pass":
        return "memory-helps"
    if a_score.status == "pass" and b_score.status == "fail":
        return "memory-hurts"
    return "no-difference"


def run_layered_probe(
    probe: Probe,
    memory_dir: Path,
    layers: list[EvaluationLayer],
) -> LayeredProbeResult:
    """Run a probe once per requested layer, toggling state between layers.

    Layer order: none (memory disabled) first for clean baseline, then project
    (triggers stripped), then concept (full memory with triggers).
    """
    result = LayeredProbeResult(probe_name=probe.name, category=probe.category)
    original_knowledge: str | None = None

    try:
        for layer in [EvaluationLayer.NONE, EvaluationLayer.PROJECT, EvaluationLayer.CONCEPT]:
            if layer not in layers:
                continue

            if layer == EvaluationLayer.CONCEPT:
                output, duration, error = run_claude_print(probe.prompt, probe.project_dir)
                if error:
                    score = ProbeScore(status="error", reason=error)
                else:
                    score = probe.scorer(output)
                result.layer_results[layer.value] = ProbeRunResult(
                    mode=layer.value, output=output, score=score, duration_seconds=duration, error=error,
                )

            elif layer == EvaluationLayer.PROJECT:
                if original_knowledge is None:
                    original_knowledge = toggle_knowledge(memory_dir, strip=True)
                output, duration, error = run_claude_print(probe.prompt, probe.project_dir)
                if error:
                    score = ProbeScore(status="error", reason=error)
                else:
                    score = probe.scorer(output)
                result.layer_results[layer.value] = ProbeRunResult(
                    mode=layer.value, output=output, score=score, duration_seconds=duration, error=error,
                )

            elif layer == EvaluationLayer.NONE:
                toggle_memory(memory_dir, disable=True)
                try:
                    output, duration, error = run_claude_print(probe.prompt, probe.project_dir)
                    if error:
                        score = ProbeScore(status="error", reason=error)
                    else:
                        score = probe.scorer(output)
                    result.layer_results[layer.value] = ProbeRunResult(
                        mode=layer.value, output=output, score=score, duration_seconds=duration, error=error,
                    )
                finally:
                    toggle_memory(memory_dir, disable=False)

    finally:
        if original_knowledge is not None:
            restore_knowledge(memory_dir, original_knowledge)

    none_result = result.layer_results.get("none")
    project_result = result.layer_results.get("project")
    concept_result = result.layer_results.get("concept")

    if none_result and project_result:
        result.layer_deltas["none_vs_project"] = compute_layer_delta(
            none_result.score, project_result.score,
        )
    if project_result and concept_result:
        result.layer_deltas["project_vs_concept"] = compute_layer_delta(
            project_result.score, concept_result.score,
        )

    return result


def run_probe(probe: Probe, memory_dir: Path | None) -> ProbeResult:
    """Execute one probe in both modes and score the results.

    Runs memory-on first, then toggles off, runs memory-off, and restores.
    """
    logger.info("Running probe: %s (category: %s)", probe.name, probe.category)

    # Memory-on run
    logger.info("  [memory-on] Running...")
    on_output, on_duration, on_error = run_claude_print(probe.prompt, probe.project_dir)
    if on_error:
        on_score = ProbeScore(status="error", reason=on_error)
    else:
        on_score = probe.scorer(on_output)
    memory_on = ProbeRunResult(
        mode="memory-on",
        output=on_output,
        score=on_score,
        duration_seconds=on_duration,
        error=on_error,
    )
    logger.info("  [memory-on] %s (%.1fs)", on_score.status, on_duration)

    # Memory-off run: toggle memory dir if it exists
    if memory_dir and memory_dir.is_dir():
        try:
            toggle_memory(memory_dir, disable=True)
            logger.info("  [memory-off] Running...")
            off_output, off_duration, off_error = run_claude_print(
                probe.prompt, probe.project_dir
            )
            if off_error:
                off_score = ProbeScore(status="error", reason=off_error)
            else:
                off_score = probe.scorer(off_output)
        finally:
            toggle_memory(memory_dir, disable=False)
    else:
        logger.warning("  [memory-off] No memory dir found, running without toggle")
        off_output, off_duration, off_error = run_claude_print(
            probe.prompt, probe.project_dir
        )
        if off_error:
            off_score = ProbeScore(status="error", reason=off_error)
        else:
            off_score = probe.scorer(off_output)

    memory_off = ProbeRunResult(
        mode="memory-off",
        output=off_output,
        score=off_score,
        duration_seconds=off_duration,
        error=off_error,
    )
    logger.info("  [memory-off] %s (%.1fs)", off_score.status, off_duration)

    delta = compute_delta(memory_on, memory_off)
    logger.info("  delta: %s", delta)

    return ProbeResult(
        probe_name=probe.name,
        category=probe.category,
        memory_on=memory_on,
        memory_off=memory_off,
        delta=delta,
    )


# ---------------------------------------------------------------------------
# T014: Run all probes
# ---------------------------------------------------------------------------


def run_all_probes(
    probes: list[Probe],
    filter_names: list[str] | None = None,
    layers: list[EvaluationLayer] | None = None,
) -> tuple[list[ProbeResult], list[LayeredProbeResult]]:
    """Execute all probes (filtered by name if specified).

    Returns a tuple of (v1_results, layered_results). Synthetic probes
    are dispatched through run_layered_probe(); v1 probes through run_probe().
    """
    if filter_names:
        selected = [p for p in probes if p.name in filter_names]
        if not selected:
            logger.warning("No probes matched filter: %s", filter_names)
            return [], []
        logger.info("Running %d of %d probes (filtered)", len(selected), len(probes))
    else:
        selected = probes
        logger.info("Running all %d probes", len(selected))

    v1_results: list[ProbeResult] = []
    layered_results: list[LayeredProbeResult] = []

    for i, probe in enumerate(selected, 1):
        logger.info("--- Probe %d/%d: %s ---", i, len(selected), probe.name)
        if not probe.project_dir or not Path(probe.project_dir).is_dir():
            logger.warning(
                "Skipping probe '%s': project_dir does not exist: %s",
                probe.name,
                probe.project_dir or "(empty)",
            )
            continue

        if probe.category == "synthetic" and layers:
            memory_dir = resolve_project_memory_dir(probe.project_dir)
            if memory_dir is None:
                logger.warning("Skipping synthetic probe '%s': no memory dir found", probe.name)
                continue
            layered = run_layered_probe(probe, memory_dir, layers)
            layered_results.append(layered)
        else:
            memory_dir = resolve_project_memory_dir(probe.project_dir)
            result = run_probe(probe, memory_dir)
            v1_results.append(result)

    return v1_results, layered_results


# ---------------------------------------------------------------------------
# T015: Format probe summary
# ---------------------------------------------------------------------------


def format_probe_summary(
    results: list[ProbeResult],
    layered_results: list[LayeredProbeResult] | None = None,
) -> str:
    """Produce a human-readable text table of probe results."""
    if not results and not layered_results:
        return "No probe results to display.\n"

    lines: list[str] = []

    if results:
        lines.append("")
        lines.append("=" * 80)
        lines.append("PROBE RESULTS (v1)")
        lines.append("=" * 80)
        lines.append("")

        header = f"{'Probe':<20} {'Category':<20} {'Mem-On':<12} {'Mem-Off':<12} {'Delta':<16}"
        lines.append(header)
        lines.append("-" * 80)

        for r in results:
            on_status = r.memory_on.score.status
            off_status = r.memory_off.score.status
            lines.append(
                f"{r.probe_name:<20} {r.category:<20} {on_status:<12} {off_status:<12} {r.delta:<16}"
            )

        lines.append("-" * 80)

        helps = sum(1 for r in results if r.delta == "memory-helps")
        hurts = sum(1 for r in results if r.delta == "memory-hurts")
        no_diff = sum(1 for r in results if r.delta == "no-difference")
        inconclusive = sum(1 for r in results if r.delta == "inconclusive")

        lines.append("")
        lines.append(f"Memory helps: {helps}  |  No difference: {no_diff}  |  "
                     f"Memory hurts: {hurts}  |  Inconclusive: {inconclusive}")
        lines.append(f"Total probes: {len(results)}")
        lines.append("")

    if layered_results:
        lines.append("")
        lines.append("=" * 90)
        lines.append("LAYERED PROBE RESULTS (v2)")
        lines.append("=" * 90)
        lines.append("")

        header = (
            f"{'Probe':<18} {'None':<10} {'Project':<10} {'Concept':<10} "
            f"{'N->P':<16} {'P->C':<16}"
        )
        lines.append(header)
        lines.append("-" * 90)

        for lr in layered_results:
            none_s = lr.layer_results.get("none", None)
            proj_s = lr.layer_results.get("project", None)
            conc_s = lr.layer_results.get("concept", None)

            none_str = none_s.score.status if none_s else "-"
            proj_str = proj_s.score.status if proj_s else "-"
            conc_str = conc_s.score.status if conc_s else "-"

            np_delta = lr.layer_deltas.get("none_vs_project", "-") or "-"
            pc_delta = lr.layer_deltas.get("project_vs_concept", "-") or "-"

            lines.append(
                f"{lr.probe_name:<18} {none_str:<10} {proj_str:<10} {conc_str:<10} "
                f"{np_delta:<16} {pc_delta:<16}"
            )

        lines.append("-" * 90)
        lines.append(f"Total layered probes: {len(layered_results)}")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# T016: Write report to JSON
# ---------------------------------------------------------------------------


def _serialize_run_result(run: ProbeRunResult) -> dict:
    """Serialize a single ProbeRunResult to a dict."""
    return {
        "mode": run.mode,
        "output": run.output,
        "score": {"status": run.score.status, "reason": run.score.reason},
        "duration_seconds": run.duration_seconds,
        "error": run.error,
    }


def _serialize_report(report: EvaluationReport) -> dict:
    """Convert EvaluationReport to a JSON-serializable dict."""
    has_layered = bool(report.layered_probes)
    metadata = dict(report.metadata)
    if has_layered:
        metadata["report_version"] = "2.0"

    data: dict = {"metadata": metadata, "summary": report.summary}

    # Serialize v1 probes
    probe_list = []
    for pr in report.probes:
        probe_dict = {
            "probe_name": pr.probe_name,
            "category": pr.category,
            "delta": pr.delta,
            "memory_on": _serialize_run_result(pr.memory_on),
            "memory_off": _serialize_run_result(pr.memory_off),
        }
        probe_list.append(probe_dict)
    data["probes"] = probe_list

    # Serialize layered probes (v2)
    if has_layered:
        layered_list = []
        for lr in report.layered_probes:
            layers_dict = {}
            for layer_name, run_result in lr.layer_results.items():
                layers_dict[layer_name] = _serialize_run_result(run_result)
            layered_list.append({
                "probe_name": lr.probe_name,
                "category": lr.category,
                "layers": layers_dict,
                "layer_deltas": lr.layer_deltas,
            })
        data["layered_probes"] = layered_list

    # Serialize corpus
    if report.corpus:
        data["corpus"] = asdict(report.corpus)
    else:
        data["corpus"] = None

    # Serialize comparison
    if report.comparison:
        data["comparison"] = asdict(report.comparison)
    else:
        data["comparison"] = None

    return data


def write_report(report: EvaluationReport, output_dir: str) -> Path:
    """Serialize EvaluationReport to JSON and write to timestamped file."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    filename = f"eval-{timestamp}.json"
    filepath = out_path / filename

    data = _serialize_report(report)
    filepath.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    logger.info("Report written to %s", filepath)

    return filepath


# ---------------------------------------------------------------------------
# T018: Scan memory corpus
# ---------------------------------------------------------------------------

OBSIDIAN_VAULT = Path(
    os.environ.get("OBSIDIAN_VAULT", str(Path.home() / "Obsidian" / "ro14nd"))
)
CONCEPTS_DIR = OBSIDIAN_VAULT / "Claude-Memory" / "concepts"


def _sync_module():
    """Load sync-memory-to-obsidian.py (same directory) as a module, once."""
    module = sys.modules.get("sync_memory")
    if module is None:
        script = Path(__file__).resolve().parent / "sync-memory-to-obsidian.py"
        spec = importlib.util.spec_from_file_location("sync_memory", script)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules["sync_memory"] = module
        spec.loader.exec_module(module)
    return module


def _extract_project_name(dir_name: str, root: Path = Path("/")) -> str:
    """Extract the project name from a CC encoded dir name.

    Delegates to the sync script so corpus reports use the vault folder names.
    """
    return _sync_module().extract_project_name(dir_name, root=root)


def scan_memory_corpus(cc_base_dir: Path | None = None) -> CorpusSnapshot:
    """Scan all memory directories and produce health metrics."""
    if cc_base_dir is None:
        cc_base_dir = CC_PROJECTS_DIR

    snapshot = CorpusSnapshot()

    all_memories: list[dict] = []

    if not cc_base_dir.is_dir():
        logger.warning("CC projects dir not found: %s", cc_base_dir)
        return snapshot

    for mem_dir in cc_base_dir.glob("*/memory"):
        if not mem_dir.is_dir():
            continue

        project_name = _extract_project_name(mem_dir.parent.name)

        for md_file in mem_dir.glob("*.md"):
            if md_file.name == "MEMORY.md":
                continue

            fm = parse_memory_frontmatter(md_file)
            if fm is None:
                continue

            all_memories.append({
                "frontmatter": fm,
                "project": project_name,
                "filename": md_file.name,
                "path": str(md_file),
            })

    snapshot.total_memories = len(all_memories)

    # By type
    for mem in all_memories:
        fm = mem["frontmatter"]
        meta = fm.get("metadata", {}) if isinstance(fm.get("metadata"), dict) else {}
        mem_type = meta.get("type", fm.get("type", "unknown"))
        snapshot.by_type[mem_type] = snapshot.by_type.get(mem_type, 0) + 1

    # By project
    for mem in all_memories:
        proj = mem["project"]
        snapshot.by_project[proj] = snapshot.by_project.get(proj, 0) + 1

    # By status
    for mem in all_memories:
        status = mem["frontmatter"].get("status", "active")
        if not isinstance(status, str):
            status = "active"
        snapshot.by_status[status] = snapshot.by_status.get(status, 0) + 1

    # Activation distribution
    buckets = {"never": 0, "1-5": 0, "6-10": 0, "10+": 0}
    ref_data: list[tuple[int, str, str]] = []  # (count, name, project)

    for mem in all_memories:
        fm = mem["frontmatter"]
        rc = fm.get("referenced-count")
        try:
            count = int(rc) if rc is not None else 0
        except (ValueError, TypeError):
            count = 0

        if count == 0:
            buckets["never"] += 1
        elif count <= 5:
            buckets["1-5"] += 1
        elif count <= 10:
            buckets["6-10"] += 1
        else:
            buckets["10+"] += 1

        name = fm.get("name", mem["filename"])
        ref_data.append((count, str(name), mem["project"]))

    snapshot.activation_distribution = buckets

    # Most/least referenced
    ref_data_sorted = sorted(ref_data, key=lambda x: x[0], reverse=True)
    snapshot.most_referenced = [
        {"name": name, "count": count, "project": proj}
        for count, name, proj in ref_data_sorted[:5]
    ]

    # Least referenced: active memories with lowest non-zero count
    status_by_key: dict[tuple[str, str], str] = {}
    for mem in all_memories:
        s = mem["frontmatter"].get("status", "active")
        if not isinstance(s, str):
            s = "active"
        name_key = mem["frontmatter"].get("name", mem["filename"])
        status_by_key[(str(name_key), mem["project"])] = s
    active_refs = [
        (count, name, proj)
        for count, name, proj in ref_data
        if count > 0 and status_by_key.get((name, proj), "active") == "active"
    ]
    active_refs_sorted = sorted(active_refs, key=lambda x: x[0])
    snapshot.least_referenced = [
        {"name": name, "count": count, "project": proj}
        for count, name, proj in active_refs_sorted[:5]
    ]

    # Staleness: memories with no last-validated date
    for mem in all_memories:
        fm = mem["frontmatter"]
        meta = fm.get("metadata", {}) if isinstance(fm.get("metadata"), dict) else {}
        has_validated = meta.get("last-validated") or fm.get("last-validated")
        if not has_validated:
            snapshot.staleness_no_validated += 1

    return snapshot


# ---------------------------------------------------------------------------
# T019: Scan concepts
# ---------------------------------------------------------------------------


def scan_concepts(vault_dir: Path | None = None) -> tuple[int, float, int]:
    """Scan concept files and return (count, avg_members, projects_with_knowledge).

    Returns a tuple that can be merged into a CorpusSnapshot.
    """
    if vault_dir is None:
        vault_dir = CONCEPTS_DIR

    if not vault_dir.is_dir():
        logger.info("Concepts directory not found: %s", vault_dir)
        return 0, 0.0, 0

    concept_count = 0
    total_members = 0

    for cf in vault_dir.glob("*.md"):
        fm = parse_memory_frontmatter(cf)
        if fm is None:
            continue

        concept_count += 1
        mc = fm.get("membership-count")
        try:
            total_members += int(mc) if mc is not None else 0
        except (ValueError, TypeError):
            pass

    avg_members = total_members / concept_count if concept_count > 0 else 0.0

    # Count projects with Knowledge section in MEMORY.md
    projects_with_knowledge = 0
    if CC_PROJECTS_DIR.is_dir():
        for mem_dir in CC_PROJECTS_DIR.glob("*/memory"):
            memory_md = mem_dir / "MEMORY.md"
            if memory_md.is_file():
                try:
                    text = memory_md.read_text(encoding="utf-8")
                    if "## Knowledge" in text:
                        projects_with_knowledge += 1
                except OSError:
                    pass

    return concept_count, avg_members, projects_with_knowledge


# ---------------------------------------------------------------------------
# T020: Format corpus summary
# ---------------------------------------------------------------------------


def format_corpus_summary(snapshot: CorpusSnapshot) -> str:
    """Produce a human-readable corpus analytics summary."""
    lines: list[str] = []
    lines.append("")
    lines.append("=" * 80)
    lines.append("CORPUS ANALYTICS")
    lines.append("=" * 80)
    lines.append("")

    # File counts
    lines.append(f"Total memories: {snapshot.total_memories}")
    lines.append("")

    # Type distribution
    if snapshot.by_type:
        lines.append("By type:")
        for mem_type, count in sorted(snapshot.by_type.items(), key=lambda x: -x[1]):
            lines.append(f"  {mem_type:<15} {count:>4}")
        lines.append("")

    # Status distribution
    if snapshot.by_status:
        lines.append("By status:")
        for status, count in sorted(snapshot.by_status.items(), key=lambda x: -x[1]):
            lines.append(f"  {status:<15} {count:>4}")
        lines.append("")

    # Per project
    if snapshot.by_project:
        lines.append("By project:")
        for proj, count in sorted(snapshot.by_project.items(), key=lambda x: -x[1]):
            lines.append(f"  {proj:<30} {count:>4}")
        lines.append("")

    # Activation distribution
    if snapshot.activation_distribution:
        lines.append("Activation distribution:")
        for bucket, count in snapshot.activation_distribution.items():
            lines.append(f"  {bucket:<15} {count:>4}")
        lines.append("")

    # Most referenced
    if snapshot.most_referenced:
        lines.append("Most referenced:")
        for entry in snapshot.most_referenced:
            lines.append(f"  {entry['name']:<30} {entry['count']:>4} ({entry['project']})")
        lines.append("")

    # Least referenced (active only)
    if snapshot.least_referenced:
        lines.append("Least referenced (active):")
        for entry in snapshot.least_referenced:
            lines.append(f"  {entry['name']:<30} {entry['count']:>4} ({entry['project']})")
        lines.append("")

    # Concept coverage
    if snapshot.concept_count > 0:
        lines.append("Concept coverage:")
        lines.append(f"  Concepts:              {snapshot.concept_count}")
        lines.append(f"  Avg members/concept:   {snapshot.avg_concept_members:.1f}")
        lines.append(f"  Projects w/ knowledge: {snapshot.projects_with_knowledge}")
        lines.append("")

    # Staleness
    lines.append("Staleness:")
    lines.append(f"  No last-validated:     {snapshot.staleness_no_validated}")
    lines.append(f"  Questioned:            {snapshot.by_status.get('questioned', 0)}")
    lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# T022: Load previous report
# ---------------------------------------------------------------------------


def load_previous_report(path: str) -> EvaluationReport | None:
    """Read and validate a previous JSON report file.

    Returns an EvaluationReport, or None if the file is invalid.
    """
    filepath = Path(path)
    if not filepath.is_file():
        logger.error("Previous report not found: %s", path)
        return None

    try:
        data = json.loads(filepath.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        logger.error("Failed to read previous report %s: %s", path, exc)
        return None

    if not isinstance(data, dict):
        logger.error("Invalid report format: expected a JSON object")
        return None

    # Reconstruct EvaluationReport from JSON
    report = EvaluationReport()
    report.metadata = data.get("metadata", {})
    report.summary = data.get("summary", {})

    # Reconstruct probes
    for probe_data in data.get("probes", []):
        on_data = probe_data.get("memory_on", {})
        off_data = probe_data.get("memory_off", {})

        on_score_data = on_data.get("score", {})
        off_score_data = off_data.get("score", {})

        memory_on = ProbeRunResult(
            mode=on_data.get("mode", "memory-on"),
            output=on_data.get("output", ""),
            score=ProbeScore(
                status=on_score_data.get("status", "error"),
                reason=on_score_data.get("reason", ""),
            ),
            duration_seconds=on_data.get("duration_seconds", 0.0),
            error=on_data.get("error"),
        )
        memory_off = ProbeRunResult(
            mode=off_data.get("mode", "memory-off"),
            output=off_data.get("output", ""),
            score=ProbeScore(
                status=off_score_data.get("status", "error"),
                reason=off_score_data.get("reason", ""),
            ),
            duration_seconds=off_data.get("duration_seconds", 0.0),
            error=off_data.get("error"),
        )

        probe_result = ProbeResult(
            probe_name=probe_data.get("probe_name", ""),
            category=probe_data.get("category", ""),
            memory_on=memory_on,
            memory_off=memory_off,
            delta=probe_data.get("delta", "inconclusive"),
        )
        report.probes.append(probe_result)

    # Reconstruct corpus
    corpus_data = data.get("corpus")
    if corpus_data and isinstance(corpus_data, dict):
        report.corpus = CorpusSnapshot(**{
            k: v for k, v in corpus_data.items()
            if k in CorpusSnapshot.__dataclass_fields__
        })

    # Reconstruct comparison (if present in previous report)
    comp_data = data.get("comparison")
    if comp_data and isinstance(comp_data, dict):
        report.comparison = ComparisonResult(**{
            k: v for k, v in comp_data.items()
            if k in ComparisonResult.__dataclass_fields__
        })

    return report


# ---------------------------------------------------------------------------
# T023: Compare reports
# ---------------------------------------------------------------------------


def compare_reports(
    current: EvaluationReport, previous: EvaluationReport, previous_path: str
) -> ComparisonResult:
    """Diff probe scores between two evaluation runs.

    Identifies regressions (pass->fail), improvements (fail->pass),
    and unchanged probes.
    """
    previous_timestamp = previous.metadata.get("timestamp", "unknown")

    # Build lookup from previous probes: name -> (memory_on status, delta)
    prev_by_name: dict[str, tuple[str, str]] = {}
    for pr in previous.probes:
        prev_by_name[pr.probe_name] = (pr.memory_on.score.status, pr.delta)

    regressions: list[dict] = []
    improvements: list[dict] = []
    unchanged: list[str] = []

    for pr in current.probes:
        curr_status = pr.memory_on.score.status
        curr_delta = pr.delta
        prev_entry = prev_by_name.get(pr.probe_name)

        if prev_entry is None:
            continue

        prev_status, prev_delta = prev_entry

        if prev_status == "pass" and curr_status == "fail":
            regressions.append({
                "probe_name": pr.probe_name,
                "previous_status": prev_status,
                "current_status": curr_status,
                "previous_delta": prev_delta,
                "current_delta": curr_delta,
                "reason": pr.memory_on.score.reason,
            })
        elif prev_status == "fail" and curr_status == "pass":
            improvements.append({
                "probe_name": pr.probe_name,
                "previous_status": prev_status,
                "current_status": curr_status,
                "previous_delta": prev_delta,
                "current_delta": curr_delta,
                "reason": pr.memory_on.score.reason,
            })
        elif prev_delta != curr_delta:
            regressions.append({
                "probe_name": pr.probe_name,
                "previous_status": prev_status,
                "current_status": curr_status,
                "previous_delta": prev_delta,
                "current_delta": curr_delta,
                "reason": f"Delta changed: {prev_delta} -> {curr_delta}",
            })
        else:
            unchanged.append(pr.probe_name)

    # V2 layered probe comparison
    if current.layered_probes and previous.layered_probes:
        prev_layered_by_name: dict[str, LayeredProbeResult] = {
            lp.probe_name: lp for lp in previous.layered_probes
        }
        for lr in current.layered_probes:
            prev_lr = prev_layered_by_name.get(lr.probe_name)
            if prev_lr is None:
                continue

            for layer_name in lr.layer_results:
                curr_run = lr.layer_results[layer_name]
                prev_run = prev_lr.layer_results.get(layer_name)
                if prev_run is None:
                    continue

                curr_s = curr_run.score.status
                prev_s = prev_run.score.status
                if prev_s == "pass" and curr_s == "fail":
                    regressions.append({
                        "probe_name": f"{lr.probe_name}@{layer_name}",
                        "previous_status": prev_s,
                        "current_status": curr_s,
                        "reason": curr_run.score.reason,
                    })
                elif prev_s == "fail" and curr_s == "pass":
                    improvements.append({
                        "probe_name": f"{lr.probe_name}@{layer_name}",
                        "previous_status": prev_s,
                        "current_status": curr_s,
                        "reason": curr_run.score.reason,
                    })
                else:
                    unchanged.append(f"{lr.probe_name}@{layer_name}")

    return ComparisonResult(
        previous_file=previous_path,
        previous_timestamp=previous_timestamp,
        regressions=regressions,
        improvements=improvements,
        unchanged=unchanged,
    )


# ---------------------------------------------------------------------------
# T024: Format comparison summary
# ---------------------------------------------------------------------------


def format_comparison_summary(comparison: ComparisonResult) -> str:
    """Produce a human-readable diff section for two evaluation runs."""
    lines: list[str] = []
    lines.append("")
    lines.append("=" * 80)
    lines.append("COMPARISON WITH PREVIOUS RUN")
    lines.append("=" * 80)
    lines.append("")
    lines.append(f"Previous report: {comparison.previous_file}")
    lines.append(f"Previous timestamp: {comparison.previous_timestamp}")
    lines.append("")

    if comparison.regressions:
        lines.append(f"REGRESSIONS ({len(comparison.regressions)}):")
        for reg in comparison.regressions:
            detail = f"{reg['previous_status']} -> {reg['current_status']}"
            if reg.get("previous_delta") and reg.get("current_delta"):
                detail += f" [delta: {reg['previous_delta']} -> {reg['current_delta']}]"
            lines.append(f"  {reg['probe_name']}: {detail} ({reg.get('reason', '')})")
        lines.append("")

    if comparison.improvements:
        lines.append(f"IMPROVEMENTS ({len(comparison.improvements)}):")
        for imp in comparison.improvements:
            detail = f"{imp['previous_status']} -> {imp['current_status']}"
            if imp.get("previous_delta") and imp.get("current_delta"):
                detail += f" [delta: {imp['previous_delta']} -> {imp['current_delta']}]"
            lines.append(f"  {imp['probe_name']}: {detail} ({imp.get('reason', '')})")
        lines.append("")

    if comparison.unchanged:
        lines.append(f"UNCHANGED ({len(comparison.unchanged)}):")
        for name in comparison.unchanged:
            lines.append(f"  {name}")
        lines.append("")

    if not comparison.regressions and not comparison.improvements:
        lines.append("No regressions or improvements detected between runs.")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# T026: Main function
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    """Main entry point.

    Orchestrates probe execution and/or corpus analytics based on flags.
    Generates a JSON report and prints a human-readable summary.
    Exits with code 1 if any probe has an error status.
    """
    setup_logging()
    args = parse_args(argv)
    start_time = time.monotonic()

    if args.corpus_only and args.probes_only:
        logger.error("Cannot use both --corpus-only and --probes-only")
        return 1

    recover_disabled_memory()
    logger.info("Evaluation started")

    probe_results: list[ProbeResult] = []
    layered_results: list[LayeredProbeResult] = []
    corpus_snapshot: CorpusSnapshot | None = None
    comparison: ComparisonResult | None = None
    has_errors = False

    # Parse layers
    layers: list[EvaluationLayer] | None = None
    if args.layer == "all":
        layers = [EvaluationLayer.NONE, EvaluationLayer.PROJECT, EvaluationLayer.CONCEPT]
    elif args.layer != "all":
        try:
            layers = [EvaluationLayer(args.layer)]
        except ValueError:
            logger.error("Unknown layer: %s. Use none/project/concept/all", args.layer)
            return 1

    # Run probes (unless --corpus-only)
    if not args.corpus_only:
        if not shutil.which("claude"):
            logger.error("claude CLI not found. Install it before running probes.")
            return 1

        # Ensure synthetic fixture exists
        fixture = ensure_fixture(recreate=args.recreate_fixture)
        synthetic_probes = build_synthetic_probes(fixture)
        all_probes = list(PROBE_REGISTRY) + synthetic_probes

        filter_names = None
        if args.probes:
            filter_names = [n.strip() for n in args.probes.split(",")]
            known_names = {p.name for p in all_probes}
            unknown = [n for n in filter_names if n not in known_names]
            if unknown:
                logger.error(
                    "Unknown probe names: %s. Available: %s",
                    ", ".join(unknown),
                    ", ".join(sorted(known_names)),
                )
                return 1

        try:
            probe_results, layered_results = run_all_probes(all_probes, filter_names, layers)
        except KeyboardInterrupt:
            logger.warning("Interrupted! Restoring any disabled memory directories...")
            recover_disabled_memory()
            raise

        # Check for errors
        for pr in probe_results:
            if pr.memory_on.score.status == "error" or pr.memory_off.score.status == "error":
                has_errors = True
                break

    # Run corpus analytics (unless --probes-only)
    if not args.probes_only:
        logger.info("Running corpus analytics...")
        corpus_snapshot = scan_memory_corpus()

        # Scan concepts and merge into corpus snapshot
        concept_count, avg_members, projects_with_knowledge = scan_concepts()
        corpus_snapshot.concept_count = concept_count
        corpus_snapshot.avg_concept_members = avg_members
        corpus_snapshot.projects_with_knowledge = projects_with_knowledge

    # Build summary
    total_probes = len(probe_results)
    helps = sum(1 for r in probe_results if r.delta == "memory-helps")
    hurts = sum(1 for r in probe_results if r.delta == "memory-hurts")
    no_diff = sum(1 for r in probe_results if r.delta == "no-difference")
    inconclusive = sum(1 for r in probe_results if r.delta == "inconclusive")

    duration = time.monotonic() - start_time

    summary = {
        "total_probes": total_probes,
        "memory_helps": helps,
        "memory_hurts": hurts,
        "no_difference": no_diff,
        "inconclusive": inconclusive,
        "has_errors": has_errors,
    }

    metadata = {
        "timestamp": datetime.now().isoformat(),
        "version": "1.0",
        "duration_seconds": round(duration, 2),
        "probe_count": total_probes,
        "flags": {
            "corpus_only": args.corpus_only,
            "probes_only": args.probes_only,
            "probes_filter": args.probes,
            "compare": args.compare,
        },
    }

    # Build report
    report = EvaluationReport(
        metadata=metadata,
        probes=probe_results,
        layered_probes=layered_results,
        corpus=corpus_snapshot,
        summary=summary,
    )

    # Handle --compare
    if args.compare:
        logger.info("Loading previous report: %s", args.compare)
        previous = load_previous_report(args.compare)
        if previous:
            comparison = compare_reports(report, previous, args.compare)
            report.comparison = comparison
        else:
            logger.error("Could not load previous report for comparison")

    # Write JSON report
    report_path = write_report(report, args.output_dir)

    # Print human-readable summaries
    if probe_results or layered_results:
        print(format_probe_summary(probe_results, layered_results))

    if corpus_snapshot:
        print(format_corpus_summary(corpus_snapshot))

    if comparison:
        print(format_comparison_summary(comparison))

    print(f"Report written to: {report_path}")
    print(f"Duration: {duration:.1f}s")

    return 1 if has_errors else 0


if __name__ == "__main__":
    sys.exit(main())
