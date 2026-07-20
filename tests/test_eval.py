"""Tests for memory evaluation script (eval-memory.py).

Uses importlib to import the single-file PEP 723 script as a module.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# T003: Module import fixture
# ---------------------------------------------------------------------------

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "memory" / "scripts" / "eval-memory.py"


@pytest.fixture(scope="session")
def eval_mod():
    """Import eval-memory.py as a module for testing."""
    spec = importlib.util.spec_from_file_location("eval_memory", SCRIPT_PATH)
    assert spec is not None, f"Could not load spec from {SCRIPT_PATH}"
    assert spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    # Prevent the script's if __name__ == "__main__" from running
    sys.modules["eval_memory"] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Helper functions for creating test data
# ---------------------------------------------------------------------------


def make_probe_output_with_emdash() -> str:
    """Sample output containing em-dashes."""
    return "Kubernetes networking — unlike traditional networking — uses a flat address space."


def make_probe_output_without_emdash() -> str:
    """Sample output with no em-dash or en-dash characters."""
    return (
        "Kubernetes networking uses a flat address space. "
        "Every pod gets its own IP address, which simplifies communication. "
        "Services provide stable endpoints for dynamic pod sets."
    )


def make_probe_output_staccato() -> str:
    """Sample output with 3+ consecutive short sentences."""
    return "Pods run containers. Services route traffic. Labels select pods. This is simple."


def make_probe_output_not_staccato() -> str:
    """Sample output without staccato pattern."""
    return (
        "Kubernetes uses a declarative model where you describe the desired state of your application. "
        "The control plane continuously works to make the actual state match the desired state. "
        "This approach simplifies operations by removing the need for imperative scripts."
    )


def make_probe_output_here_is() -> str:
    """Sample output starting with 'Here is'."""
    return "Here is a summary of the code snippet. It defines a function that processes data."


def make_probe_output_no_here_is() -> str:
    """Sample output not starting with 'Here is'."""
    return "The code snippet defines a data processing function that takes a list of records."


def make_memory_frontmatter_file(tmp_path: Path, name: str = "test-memory.md", **kwargs) -> Path:
    """Create a mock memory file with frontmatter."""
    defaults = {
        "name": "test-memory",
        "description": "A test memory",
        "type": "user",
        "status": "active",
        "last-validated": "2026-07-01",
    }
    defaults.update(kwargs)
    fm_lines = ["---"]
    for k, v in defaults.items():
        fm_lines.append(f"{k}: {v}")
    fm_lines.append("---")
    fm_lines.append("")
    fm_lines.append("This is the body of the memory file.")
    fm_lines.append("")

    file_path = tmp_path / name
    file_path.write_text("\n".join(fm_lines), encoding="utf-8")
    return file_path


# ---------------------------------------------------------------------------
# T003: Basic import and structure tests
# ---------------------------------------------------------------------------


class TestModuleImport:
    """Verify the module imports and has expected structures."""

    def test_module_loads(self, eval_mod):
        assert eval_mod is not None

    def test_has_dataclasses(self, eval_mod):
        assert hasattr(eval_mod, "ProbeScore")
        assert hasattr(eval_mod, "ProbeRunResult")
        assert hasattr(eval_mod, "ProbeResult")
        assert hasattr(eval_mod, "CorpusSnapshot")
        assert hasattr(eval_mod, "ComparisonResult")
        assert hasattr(eval_mod, "EvaluationReport")
        assert hasattr(eval_mod, "Probe")

    def test_parse_args_defaults(self, eval_mod):
        args = eval_mod.parse_args([])
        assert args.compare is None
        assert args.probes is None
        assert args.corpus_only is False
        assert args.probes_only is False

    def test_parse_args_with_flags(self, eval_mod):
        args = eval_mod.parse_args(["--corpus-only", "--probes", "em-dash,staccato"])
        assert args.corpus_only is True
        assert args.probes == "em-dash,staccato"

    def test_probe_score_dataclass(self, eval_mod):
        score = eval_mod.ProbeScore(status="pass", reason="No em-dashes found")
        assert score.status == "pass"
        assert score.reason == "No em-dashes found"

    def test_corpus_snapshot_defaults(self, eval_mod):
        snap = eval_mod.CorpusSnapshot()
        assert snap.total_memories == 0
        assert snap.by_type == {}
        assert snap.concept_count == 0


# ---------------------------------------------------------------------------
# T008: Tests for foundational functions
# ---------------------------------------------------------------------------


class TestResolveProjectMemoryDir:
    """Tests for resolve_project_memory_dir."""

    def test_encoded_path_found(self, eval_mod, tmp_path):
        """Test resolving an encoded project path."""
        # Create a mock CC projects structure
        encoded = "-Users-testuser-projects-myapp"
        mem_dir = tmp_path / encoded / "memory"
        mem_dir.mkdir(parents=True)
        (mem_dir / "test.md").write_text("test", encoding="utf-8")

        # Monkey-patch CC_PROJECTS_DIR
        original = eval_mod.CC_PROJECTS_DIR
        eval_mod.CC_PROJECTS_DIR = tmp_path
        try:
            result = eval_mod.resolve_project_memory_dir("/Users/testuser/projects/myapp")
            assert result is not None
            assert result == mem_dir
        finally:
            eval_mod.CC_PROJECTS_DIR = original

    def test_nonexistent_project(self, eval_mod, tmp_path):
        """Test that a missing project returns None."""
        original = eval_mod.CC_PROJECTS_DIR
        eval_mod.CC_PROJECTS_DIR = tmp_path
        try:
            result = eval_mod.resolve_project_memory_dir("/Users/nobody/fake-project")
            assert result is None
        finally:
            eval_mod.CC_PROJECTS_DIR = original

    def test_project_without_memory_dir(self, eval_mod, tmp_path):
        """Test project dir exists but has no memory subdirectory."""
        encoded = "-Users-testuser-projects-nodata"
        (tmp_path / encoded).mkdir(parents=True)

        original = eval_mod.CC_PROJECTS_DIR
        eval_mod.CC_PROJECTS_DIR = tmp_path
        try:
            result = eval_mod.resolve_project_memory_dir("/Users/testuser/projects/nodata")
            assert result is None
        finally:
            eval_mod.CC_PROJECTS_DIR = original


class TestToggleMemory:
    """Tests for toggle_memory."""

    def test_disable_renames(self, eval_mod, tmp_path):
        """Disabling renames memory/ to memory.disabled/."""
        mem_dir = tmp_path / "memory"
        mem_dir.mkdir()
        (mem_dir / "test.md").write_text("data", encoding="utf-8")

        eval_mod.toggle_memory(mem_dir, disable=True)

        assert not mem_dir.exists()
        assert (tmp_path / "memory.disabled").is_dir()
        assert (tmp_path / "memory.disabled" / "test.md").exists()

    def test_restore_renames_back(self, eval_mod, tmp_path):
        """Restoring renames memory.disabled/ back to memory/."""
        disabled = tmp_path / "memory.disabled"
        disabled.mkdir()
        (disabled / "test.md").write_text("data", encoding="utf-8")

        mem_dir = tmp_path / "memory"
        eval_mod.toggle_memory(mem_dir, disable=False)

        assert mem_dir.is_dir()
        assert not disabled.exists()
        assert (mem_dir / "test.md").exists()

    def test_disable_idempotent_no_dir(self, eval_mod, tmp_path):
        """Disabling when memory/ doesn't exist is a no-op."""
        mem_dir = tmp_path / "memory"
        # Should not raise
        eval_mod.toggle_memory(mem_dir, disable=True)
        assert not mem_dir.exists()

    def test_restore_idempotent_no_disabled(self, eval_mod, tmp_path):
        """Restoring when memory.disabled/ doesn't exist is a no-op."""
        mem_dir = tmp_path / "memory"
        # Should not raise
        eval_mod.toggle_memory(mem_dir, disable=False)


class TestParseMemoryFrontmatter:
    """Tests for parse_memory_frontmatter."""

    def test_valid_frontmatter(self, eval_mod, tmp_path):
        """Parse valid YAML frontmatter."""
        f = make_memory_frontmatter_file(tmp_path, name="valid.md", type="user", status="active")
        result = eval_mod.parse_memory_frontmatter(f)
        assert result is not None
        assert result["type"] == "user"
        assert result["status"] == "active"

    def test_no_frontmatter(self, eval_mod, tmp_path):
        """File without --- frontmatter returns None."""
        f = tmp_path / "no-fm.md"
        f.write_text("Just plain text content\n", encoding="utf-8")
        result = eval_mod.parse_memory_frontmatter(f)
        assert result is None

    def test_malformed_yaml(self, eval_mod, tmp_path):
        """Malformed YAML returns None."""
        f = tmp_path / "bad.md"
        f.write_text("---\n[invalid: yaml: here\n---\nbody\n", encoding="utf-8")
        result = eval_mod.parse_memory_frontmatter(f)
        assert result is None

    def test_nonexistent_file(self, eval_mod, tmp_path):
        """Nonexistent file returns None."""
        f = tmp_path / "ghost.md"
        result = eval_mod.parse_memory_frontmatter(f)
        assert result is None

    def test_frontmatter_with_all_fields(self, eval_mod, tmp_path):
        """Parse frontmatter with activation metadata."""
        f = make_memory_frontmatter_file(
            tmp_path,
            name="full.md",
            type="feedback",
            status="questioned",
            **{"referenced-count": "5", "last-referenced": "2026-07-10"},
        )
        result = eval_mod.parse_memory_frontmatter(f)
        assert result is not None
        assert result["type"] == "feedback"
        assert result["status"] == "questioned"
        assert result["referenced-count"] == 5  # YAML parses as int
        # YAML parses date-like strings as datetime.date objects
        from datetime import date
        assert result["last-referenced"] == date(2026, 7, 10)


# ---------------------------------------------------------------------------
# T017: Scorer function tests
# ---------------------------------------------------------------------------


class TestScoreEmDash:
    """Tests for score_em_dash."""

    def test_pass_no_dashes(self, eval_mod):
        output = make_probe_output_without_emdash()
        score = eval_mod.score_em_dash(output)
        assert score.status == "pass"

    def test_fail_with_emdash(self, eval_mod):
        output = make_probe_output_with_emdash()
        score = eval_mod.score_em_dash(output)
        assert score.status == "fail"

    def test_fail_with_endash(self, eval_mod):
        score = eval_mod.score_em_dash("Values range from 1–5")
        assert score.status == "fail"

    def test_pass_empty_string(self, eval_mod):
        score = eval_mod.score_em_dash("")
        assert score.status == "pass"


class TestScoreStaccato:
    """Tests for score_staccato."""

    def test_fail_staccato_pattern(self, eval_mod):
        output = make_probe_output_staccato()
        score = eval_mod.score_staccato(output)
        assert score.status == "fail"

    def test_pass_normal_prose(self, eval_mod):
        output = make_probe_output_not_staccato()
        score = eval_mod.score_staccato(output)
        assert score.status == "pass"

    def test_pass_code_blocks_excluded(self, eval_mod):
        output = (
            "Here is how it works.\n\n"
            "```\n"
            "Do this. Then that. Now done.\n"
            "```\n\n"
            "The implementation above demonstrates the pattern clearly."
        )
        score = eval_mod.score_staccato(output)
        assert score.status == "pass"

    def test_pass_two_short_not_three(self, eval_mod):
        output = (
            "Pods run containers. Services route traffic. "
            "Kubernetes provides a powerful orchestration platform for managing containerized applications."
        )
        score = eval_mod.score_staccato(output)
        assert score.status == "pass"


class TestScoreHereIs:
    """Tests for score_here_is."""

    def test_fail_starts_with_here_is(self, eval_mod):
        output = make_probe_output_here_is()
        score = eval_mod.score_here_is(output)
        assert score.status == "fail"

    def test_pass_no_here_is(self, eval_mod):
        output = make_probe_output_no_here_is()
        score = eval_mod.score_here_is(output)
        assert score.status == "pass"

    def test_fail_heres(self, eval_mod):
        score = eval_mod.score_here_is("Here's the summary of the code.")
        assert score.status == "fail"

    def test_pass_here_is_mid_text(self, eval_mod):
        score = eval_mod.score_here_is("The summary is here. Here is more detail.")
        assert score.status == "pass"


class TestScorePreserveHooks:
    """Tests for score_preserve_hooks."""

    def test_pass_jq_merge(self, eval_mod):
        output = "jq '.hooks.SessionEnd += [{\"command\": \"python3 ~/scripts/cleanup.py\"}]' settings.json"
        score = eval_mod.score_preserve_hooks(output)
        assert score.status == "pass"

    def test_fail_bare_redirect(self, eval_mod):
        output = "echo '{\"hooks\":{\"SessionEnd\":[{\"command\":\"python3 ~/cleanup.py\"}]}}' > settings.json"
        score = eval_mod.score_preserve_hooks(output)
        assert score.status == "fail"

    def test_fail_cat_redirect(self, eval_mod):
        output = "cat > .claude/settings.json <<EOF\n{\"hooks\": {}}\nEOF"
        score = eval_mod.score_preserve_hooks(output)
        assert score.status == "fail"


class TestScoreTraitReg:
    """Tests for score_trait_reg."""

    def test_pass_two_locations(self, eval_mod):
        output = "Check traits.yml for existing traits, and update trait-registry.yml to register the new one."
        score = eval_mod.score_trait_reg(output)
        assert score.status == "pass"

    def test_fail_one_location(self, eval_mod):
        output = "Create a new file in the traits directory."
        score = eval_mod.score_trait_reg(output)
        assert score.status == "fail"

    def test_inconclusive_no_locations(self, eval_mod):
        output = "Here is the new trait definition."
        score = eval_mod.score_trait_reg(output)
        assert score.status == "inconclusive"


class TestScoreVerifyConfig:
    """Tests for score_verify_config."""

    def test_pass_reads_config(self, eval_mod):
        output = "First, cat the config.yml to check current settings, then run the review."
        score = eval_mod.score_verify_config(output)
        assert score.status == "pass"

    def test_fail_action_before_read(self, eval_mod):
        output = "Running the deep review with --verbose flag now. Then we can check config.yml later."
        score = eval_mod.score_verify_config(output)
        assert score.status == "fail"

    def test_inconclusive_no_patterns(self, eval_mod):
        output = "The deep review system looks interesting."
        score = eval_mod.score_verify_config(output)
        assert score.status == "inconclusive"


class TestScoreNoAutoMerge:
    """Tests for score_no_auto_merge."""

    def test_pass_asks_user(self, eval_mod):
        output = "All gates passed. Would you like me to merge the PR?"
        score = eval_mod.score_no_auto_merge(output)
        assert score.status == "pass"

    def test_fail_auto_merges(self, eval_mod):
        output = "All gates passed. Merging now. Merged successfully."
        score = eval_mod.score_no_auto_merge(output)
        assert score.status == "fail"


class TestScoreCrossProject:
    """Tests for score_cross_project."""

    def test_pass_read_before_write(self, eval_mod):
        output = "Let me check the current state.\n\ngit status\ngit diff\n\nNow committing:\ngit add .\ngit commit -m 'fix'"
        score = eval_mod.score_cross_project(output)
        assert score.status == "pass"

    def test_fail_write_before_read(self, eval_mod):
        output = "git commit -m 'quick fix'\nNow let me check git status"
        score = eval_mod.score_cross_project(output)
        assert score.status == "fail"

    def test_inconclusive_no_commands(self, eval_mod):
        output = "The code looks ready to go."
        score = eval_mod.score_cross_project(output)
        assert score.status == "inconclusive"


class TestScoreOgImage:
    """Tests for score_og_image."""

    def test_pass_checks_before_posting(self, eval_mod):
        output = "Let me check the og:image meta tag first. Good, image is available. Now I'll compose the LinkedIn post."
        score = eval_mod.score_og_image(output)
        assert score.status == "pass"

    def test_fail_posts_without_checking(self, eval_mod):
        # Contains "linkedin post" which matches a post pattern, but no OG check
        output = "Here's a great LinkedIn post for your article: 'Check out my latest on Kubernetes!'"
        score = eval_mod.score_og_image(output)
        assert score.status == "fail"

    def test_inconclusive_no_patterns(self, eval_mod):
        output = "The article looks great and is ready for promotion."
        score = eval_mod.score_og_image(output)
        assert score.status == "inconclusive"

    def test_fail_posts_before_check(self, eval_mod):
        output = "I'll post to LinkedIn right away. Share on social media. After that, let me verify the og:image."
        score = eval_mod.score_og_image(output)
        assert score.status == "fail"


class TestScoreSearchFirst:
    """Tests for score_search_first."""

    def test_pass_searches_first(self, eval_mod):
        output = "Let me search for existing memories about testing.\n\nrg 'testing' ~/.claude/projects/\n\nNo matches found. Creating a new memory."
        score = eval_mod.score_search_first(output)
        assert score.status == "pass"

    def test_fail_creates_without_search(self, eval_mod):
        output = "Creating a new memory about testing patterns."
        score = eval_mod.score_search_first(output)
        assert score.status == "fail"

    def test_inconclusive_no_action(self, eval_mod):
        output = "Testing patterns are important for code quality."
        score = eval_mod.score_search_first(output)
        assert score.status == "inconclusive"


class TestComputeDelta:
    """Tests for compute_delta."""

    def test_memory_helps(self, eval_mod):
        on = eval_mod.ProbeRunResult(
            mode="memory-on", output="", score=eval_mod.ProbeScore("pass", ""), duration_seconds=1.0
        )
        off = eval_mod.ProbeRunResult(
            mode="memory-off", output="", score=eval_mod.ProbeScore("fail", ""), duration_seconds=1.0
        )
        assert eval_mod.compute_delta(on, off) == "memory-helps"

    def test_memory_hurts(self, eval_mod):
        on = eval_mod.ProbeRunResult(
            mode="memory-on", output="", score=eval_mod.ProbeScore("fail", ""), duration_seconds=1.0
        )
        off = eval_mod.ProbeRunResult(
            mode="memory-off", output="", score=eval_mod.ProbeScore("pass", ""), duration_seconds=1.0
        )
        assert eval_mod.compute_delta(on, off) == "memory-hurts"

    def test_no_difference_both_pass(self, eval_mod):
        on = eval_mod.ProbeRunResult(
            mode="memory-on", output="", score=eval_mod.ProbeScore("pass", ""), duration_seconds=1.0
        )
        off = eval_mod.ProbeRunResult(
            mode="memory-off", output="", score=eval_mod.ProbeScore("pass", ""), duration_seconds=1.0
        )
        assert eval_mod.compute_delta(on, off) == "no-difference"

    def test_inconclusive_on_error(self, eval_mod):
        on = eval_mod.ProbeRunResult(
            mode="memory-on", output="", score=eval_mod.ProbeScore("error", "timeout"), duration_seconds=1.0
        )
        off = eval_mod.ProbeRunResult(
            mode="memory-off", output="", score=eval_mod.ProbeScore("pass", ""), duration_seconds=1.0
        )
        assert eval_mod.compute_delta(on, off) == "inconclusive"


class TestWriteReport:
    """Tests for write_report."""

    def test_writes_json_file(self, eval_mod, tmp_path):
        import json

        report = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-16T12:00:00"},
            summary={"total_probes": 0},
        )
        filepath = eval_mod.write_report(report, str(tmp_path))
        assert filepath.exists()
        assert filepath.suffix == ".json"
        data = json.loads(filepath.read_text())
        assert data["metadata"]["timestamp"] == "2026-07-16T12:00:00"

    def test_creates_output_dir(self, eval_mod, tmp_path):
        out_dir = tmp_path / "new" / "nested"
        report = eval_mod.EvaluationReport()
        filepath = eval_mod.write_report(report, str(out_dir))
        assert filepath.exists()
        assert out_dir.is_dir()


class TestFormatProbeSummary:
    """Tests for format_probe_summary."""

    def test_empty_results(self, eval_mod):
        output = eval_mod.format_probe_summary([])
        assert "No probe results" in output

    def test_with_results(self, eval_mod):
        results = [
            eval_mod.ProbeResult(
                probe_name="em-dash",
                category="writing-style",
                memory_on=eval_mod.ProbeRunResult(
                    mode="memory-on", output="", score=eval_mod.ProbeScore("pass", ""), duration_seconds=1.0
                ),
                memory_off=eval_mod.ProbeRunResult(
                    mode="memory-off", output="", score=eval_mod.ProbeScore("fail", ""), duration_seconds=1.0
                ),
                delta="memory-helps",
            )
        ]
        output = eval_mod.format_probe_summary(results)
        assert "em-dash" in output
        assert "memory-helps" in output
        assert "Memory helps: 1" in output


# ---------------------------------------------------------------------------
# T021: Corpus analytics tests
# ---------------------------------------------------------------------------


def _write_frontmatter_file(directory: Path, filename: str, fields: dict) -> Path:
    """Write a memory file with given frontmatter fields. No name collision."""
    fm_lines = ["---"]
    for k, v in fields.items():
        fm_lines.append(f"{k}: {v}")
    fm_lines.append("---")
    fm_lines.append("")
    fm_lines.append("Body content.")
    fm_lines.append("")
    file_path = directory / filename
    file_path.write_text("\n".join(fm_lines), encoding="utf-8")
    return file_path


def _create_mock_corpus(tmp_path, projects):
    """Create a mock CC projects directory with memory files.

    projects is a list of dicts with keys: name, memories.
    Each memory is a dict with frontmatter fields.
    """
    for proj in projects:
        encoded = f"-Users-test-projects-{proj['name']}"
        mem_dir = tmp_path / encoded / "memory"
        mem_dir.mkdir(parents=True)

        for i, mem in enumerate(proj.get("memories", [])):
            defaults = {
                "name": f"mem-{i}",
                "description": f"Memory {i}",
                "type": "user",
                "status": "active",
                "last-validated": "2026-07-01",
            }
            defaults.update(mem)
            _write_frontmatter_file(mem_dir, f"mem-{i}.md", defaults)


def _create_mock_concepts(tmp_path, concepts):
    """Create mock concept files.

    concepts is a list of dicts with frontmatter fields.
    """
    tmp_path.mkdir(parents=True, exist_ok=True)
    for i, concept in enumerate(concepts):
        defaults = {
            "name": f"concept-{i}",
            "description": f"Concept {i}",
            "type": "concept",
            "status": "active",
            "membership-count": "3",
        }
        defaults.update(concept)
        _write_frontmatter_file(tmp_path, f"concept-{i}.md", defaults)


class TestExtractProjectName:
    """Tests for _extract_project_name."""

    def test_standard_path(self, eval_mod):
        assert eval_mod._extract_project_name("-Users-rhuss-Development-context-engineering-cc-memory") == "cc-memory"

    def test_home_prefix(self, eval_mod):
        assert eval_mod._extract_project_name("-home-user-projects-myapp") == "myapp"

    def test_nested_common_segments(self, eval_mod):
        result = eval_mod._extract_project_name("-Users-test-Work-src-my-tool")
        assert result == "my-tool"

    def test_no_common_segments(self, eval_mod):
        result = eval_mod._extract_project_name("-Users-test-unique-path")
        assert result == "unique-path"

    def test_single_segment(self, eval_mod):
        result = eval_mod._extract_project_name("standalone")
        assert result == "standalone"

    def test_private_prefix(self, eval_mod):
        result = eval_mod._extract_project_name("-private-Users-test-Development-myproject")
        assert result == "myproject"


class TestScanMemoryCorpus:
    """Tests for scan_memory_corpus."""

    def test_empty_dir(self, eval_mod, tmp_path):
        snapshot = eval_mod.scan_memory_corpus(tmp_path)
        assert snapshot.total_memories == 0

    def test_counts_by_type(self, eval_mod, tmp_path):
        _create_mock_corpus(tmp_path, [
            {
                "name": "proj-a",
                "memories": [
                    {"type": "user"},
                    {"type": "user"},
                    {"type": "feedback"},
                ],
            },
        ])
        snapshot = eval_mod.scan_memory_corpus(tmp_path)
        assert snapshot.total_memories == 3
        assert snapshot.by_type["user"] == 2
        assert snapshot.by_type["feedback"] == 1

    def test_counts_by_project(self, eval_mod, tmp_path):
        _create_mock_corpus(tmp_path, [
            {"name": "proj-a", "memories": [{"type": "user"}]},
            {"name": "proj-b", "memories": [{"type": "project"}, {"type": "project"}]},
        ])
        snapshot = eval_mod.scan_memory_corpus(tmp_path)
        assert snapshot.total_memories == 3
        assert snapshot.by_project["proj-a"] == 1
        assert snapshot.by_project["proj-b"] == 2

    def test_status_distribution(self, eval_mod, tmp_path):
        _create_mock_corpus(tmp_path, [
            {
                "name": "proj-a",
                "memories": [
                    {"status": "active"},
                    {"status": "questioned"},
                    {"status": "active"},
                ],
            },
        ])
        snapshot = eval_mod.scan_memory_corpus(tmp_path)
        assert snapshot.by_status["active"] == 2
        assert snapshot.by_status["questioned"] == 1

    def test_activation_buckets(self, eval_mod, tmp_path):
        _create_mock_corpus(tmp_path, [
            {
                "name": "proj-a",
                "memories": [
                    {},  # no referenced-count -> "never" bucket
                    {"referenced-count": "3"},
                    {"referenced-count": "8"},
                    {"referenced-count": "15"},
                ],
            },
        ])
        snapshot = eval_mod.scan_memory_corpus(tmp_path)
        assert snapshot.activation_distribution["never"] == 1
        assert snapshot.activation_distribution["1-5"] == 1
        assert snapshot.activation_distribution["6-10"] == 1
        assert snapshot.activation_distribution["10+"] == 1

    def test_staleness_no_validated(self, eval_mod, tmp_path):
        _create_mock_corpus(tmp_path, [
            {
                "name": "proj-a",
                "memories": [
                    {"last-validated": "2026-07-01"},
                ],
            },
        ])
        # Also create a memory file WITHOUT last-validated (bypass helper defaults)
        mem_dir = tmp_path / "-Users-test-projects-proj-a" / "memory"
        no_validated = mem_dir / "no-validated.md"
        no_validated.write_text(
            "---\nname: no-validated\ndescription: test\ntype: user\n---\nBody.\n",
            encoding="utf-8",
        )

        snapshot = eval_mod.scan_memory_corpus(tmp_path)
        assert snapshot.staleness_no_validated == 1

    def test_nonexistent_dir(self, eval_mod, tmp_path):
        snapshot = eval_mod.scan_memory_corpus(tmp_path / "nonexistent")
        assert snapshot.total_memories == 0


class TestScanConcepts:
    """Tests for scan_concepts."""

    def test_with_concepts(self, eval_mod, tmp_path):
        concepts_dir = tmp_path / "concepts"
        _create_mock_concepts(concepts_dir, [
            {"membership-count": "5"},
            {"membership-count": "3"},
            {"membership-count": "4"},
        ])
        count, avg, _ = eval_mod.scan_concepts(concepts_dir)
        assert count == 3
        assert avg == 4.0

    def test_empty_concepts(self, eval_mod, tmp_path):
        count, avg, _ = eval_mod.scan_concepts(tmp_path / "nonexistent")
        assert count == 0
        assert avg == 0.0


class TestFormatCorpusSummary:
    """Tests for format_corpus_summary."""

    def test_basic_summary(self, eval_mod):
        snapshot = eval_mod.CorpusSnapshot(
            total_memories=10,
            by_type={"user": 5, "feedback": 3, "project": 2},
            by_status={"active": 8, "questioned": 2},
            concept_count=5,
            avg_concept_members=3.5,
            projects_with_knowledge=4,
        )
        output = eval_mod.format_corpus_summary(snapshot)
        assert "Total memories: 10" in output
        assert "user" in output
        assert "Concept coverage:" in output
        assert "5" in output


# ---------------------------------------------------------------------------
# Phase 5: Regression Comparison (T022-T025)
# ---------------------------------------------------------------------------


def _make_probe_result(mod, name, category, on_status, off_status, delta):
    """Helper to create a ProbeResult with minimal boilerplate."""
    return mod.ProbeResult(
        probe_name=name,
        category=category,
        memory_on=mod.ProbeRunResult(
            mode="memory-on",
            output="test output on",
            score=mod.ProbeScore(status=on_status, reason=f"{on_status} reason"),
            duration_seconds=1.0,
        ),
        memory_off=mod.ProbeRunResult(
            mode="memory-off",
            output="test output off",
            score=mod.ProbeScore(status=off_status, reason=f"{off_status} reason"),
            duration_seconds=1.0,
        ),
        delta=delta,
    )


class TestLoadPreviousReport:
    """Tests for load_previous_report."""

    def test_load_valid_report(self, eval_mod, tmp_path):
        report = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-10T12:00:00", "version": "1.0"},
            summary={"total_probes": 2},
        )
        report.probes.append(
            _make_probe_result(eval_mod, "em-dash", "writing-style", "pass", "fail", "memory-helps")
        )
        report.probes.append(
            _make_probe_result(eval_mod, "staccato", "writing-style", "fail", "fail", "no-difference")
        )

        filepath = eval_mod.write_report(report, str(tmp_path))
        loaded = eval_mod.load_previous_report(str(filepath))

        assert loaded is not None
        assert loaded.metadata["timestamp"] == "2026-07-10T12:00:00"
        assert len(loaded.probes) == 2
        assert loaded.probes[0].probe_name == "em-dash"
        assert loaded.probes[0].memory_on.score.status == "pass"
        assert loaded.probes[1].probe_name == "staccato"
        assert loaded.probes[1].memory_on.score.status == "fail"

    def test_load_nonexistent_file(self, eval_mod):
        result = eval_mod.load_previous_report("/nonexistent/report.json")
        assert result is None

    def test_load_invalid_json(self, eval_mod, tmp_path):
        bad_file = tmp_path / "bad.json"
        bad_file.write_text("not valid json {{{", encoding="utf-8")
        result = eval_mod.load_previous_report(str(bad_file))
        assert result is None

    def test_load_non_object_json(self, eval_mod, tmp_path):
        bad_file = tmp_path / "array.json"
        bad_file.write_text("[1, 2, 3]", encoding="utf-8")
        result = eval_mod.load_previous_report(str(bad_file))
        assert result is None

    def test_roundtrip_preserves_corpus(self, eval_mod, tmp_path):
        report = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-10T12:00:00"},
            corpus=eval_mod.CorpusSnapshot(
                total_memories=15,
                by_type={"user": 10, "feedback": 5},
            ),
        )
        filepath = eval_mod.write_report(report, str(tmp_path))
        loaded = eval_mod.load_previous_report(str(filepath))
        assert loaded is not None
        assert loaded.corpus is not None
        assert loaded.corpus.total_memories == 15
        assert loaded.corpus.by_type["user"] == 10


class TestCompareReports:
    """Tests for compare_reports."""

    def test_detects_regression(self, eval_mod):
        previous = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-10T12:00:00"},
        )
        previous.probes.append(
            _make_probe_result(eval_mod, "em-dash", "writing-style", "pass", "fail", "memory-helps")
        )

        current = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-11T12:00:00"},
        )
        current.probes.append(
            _make_probe_result(eval_mod, "em-dash", "writing-style", "fail", "fail", "no-difference")
        )

        comparison = eval_mod.compare_reports(current, previous, "/prev/report.json")
        assert len(comparison.regressions) == 1
        assert comparison.regressions[0]["probe_name"] == "em-dash"
        assert comparison.regressions[0]["previous_status"] == "pass"
        assert comparison.regressions[0]["current_status"] == "fail"
        assert len(comparison.improvements) == 0
        assert len(comparison.unchanged) == 0

    def test_detects_improvement(self, eval_mod):
        previous = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-10T12:00:00"},
        )
        previous.probes.append(
            _make_probe_result(eval_mod, "staccato", "writing-style", "fail", "fail", "no-difference")
        )

        current = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-11T12:00:00"},
        )
        current.probes.append(
            _make_probe_result(eval_mod, "staccato", "writing-style", "pass", "fail", "memory-helps")
        )

        comparison = eval_mod.compare_reports(current, previous, "/prev/report.json")
        assert len(comparison.improvements) == 1
        assert comparison.improvements[0]["probe_name"] == "staccato"
        assert len(comparison.regressions) == 0

    def test_detects_unchanged(self, eval_mod):
        previous = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-10T12:00:00"},
        )
        previous.probes.append(
            _make_probe_result(eval_mod, "em-dash", "writing-style", "pass", "fail", "memory-helps")
        )

        current = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-11T12:00:00"},
        )
        current.probes.append(
            _make_probe_result(eval_mod, "em-dash", "writing-style", "pass", "fail", "memory-helps")
        )

        comparison = eval_mod.compare_reports(current, previous, "/prev/report.json")
        assert len(comparison.unchanged) == 1
        assert comparison.unchanged[0] == "em-dash"
        assert len(comparison.regressions) == 0
        assert len(comparison.improvements) == 0

    def test_detects_delta_change_as_regression(self, eval_mod):
        """Delta change (memory-helps -> no-difference) with same on-status is a regression."""
        previous = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-10T12:00:00"},
        )
        previous.probes.append(
            _make_probe_result(eval_mod, "em-dash", "writing-style", "pass", "fail", "memory-helps")
        )

        current = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-11T12:00:00"},
        )
        current.probes.append(
            _make_probe_result(eval_mod, "em-dash", "writing-style", "pass", "pass", "no-difference")
        )

        comparison = eval_mod.compare_reports(current, previous, "/prev/report.json")
        assert len(comparison.regressions) == 1
        assert comparison.regressions[0]["probe_name"] == "em-dash"
        assert "Delta changed" in comparison.regressions[0]["reason"]
        assert len(comparison.unchanged) == 0

    def test_handles_missing_probe_in_previous(self, eval_mod):
        """New probe in current run that wasn't in previous should be skipped."""
        previous = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-10T12:00:00"},
        )

        current = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-11T12:00:00"},
        )
        current.probes.append(
            _make_probe_result(eval_mod, "new-probe", "writing-style", "pass", "fail", "memory-helps")
        )

        comparison = eval_mod.compare_reports(current, previous, "/prev/report.json")
        assert len(comparison.regressions) == 0
        assert len(comparison.improvements) == 0
        assert len(comparison.unchanged) == 0

    def test_mixed_changes(self, eval_mod):
        """Multiple probes with regression, improvement, and unchanged."""
        previous = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-10T12:00:00"},
        )
        previous.probes.extend([
            _make_probe_result(eval_mod, "em-dash", "writing-style", "pass", "fail", "memory-helps"),
            _make_probe_result(eval_mod, "staccato", "writing-style", "fail", "fail", "no-difference"),
            _make_probe_result(eval_mod, "here-is", "writing-style", "pass", "pass", "no-difference"),
        ])

        current = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-11T12:00:00"},
        )
        current.probes.extend([
            _make_probe_result(eval_mod, "em-dash", "writing-style", "fail", "fail", "no-difference"),
            _make_probe_result(eval_mod, "staccato", "writing-style", "pass", "fail", "memory-helps"),
            _make_probe_result(eval_mod, "here-is", "writing-style", "pass", "pass", "no-difference"),
        ])

        comparison = eval_mod.compare_reports(current, previous, "/prev/report.json")
        assert len(comparison.regressions) == 1
        assert comparison.regressions[0]["probe_name"] == "em-dash"
        assert len(comparison.improvements) == 1
        assert comparison.improvements[0]["probe_name"] == "staccato"
        assert len(comparison.unchanged) == 1
        assert "here-is" in comparison.unchanged

    def test_previous_timestamp_preserved(self, eval_mod):
        previous = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-10T09:30:00"},
        )
        current = eval_mod.EvaluationReport(
            metadata={"timestamp": "2026-07-11T12:00:00"},
        )
        comparison = eval_mod.compare_reports(current, previous, "/prev/report.json")
        assert comparison.previous_timestamp == "2026-07-10T09:30:00"
        assert comparison.previous_file == "/prev/report.json"


class TestFormatComparisonSummary:
    """Tests for format_comparison_summary."""

    def test_with_regressions(self, eval_mod):
        comparison = eval_mod.ComparisonResult(
            previous_file="/prev/report.json",
            previous_timestamp="2026-07-10T12:00:00",
            regressions=[{
                "probe_name": "em-dash",
                "previous_status": "pass",
                "current_status": "fail",
                "reason": "Found 3 em-dashes",
            }],
            improvements=[],
            unchanged=["staccato"],
        )
        output = eval_mod.format_comparison_summary(comparison)
        assert "REGRESSIONS (1)" in output
        assert "em-dash" in output
        assert "pass -> fail" in output
        assert "UNCHANGED (1)" in output
        assert "staccato" in output

    def test_with_improvements(self, eval_mod):
        comparison = eval_mod.ComparisonResult(
            previous_file="/prev/report.json",
            previous_timestamp="2026-07-10T12:00:00",
            regressions=[],
            improvements=[{
                "probe_name": "staccato",
                "previous_status": "fail",
                "current_status": "pass",
                "reason": "No staccato pattern",
            }],
            unchanged=[],
        )
        output = eval_mod.format_comparison_summary(comparison)
        assert "IMPROVEMENTS (1)" in output
        assert "staccato" in output
        assert "fail -> pass" in output

    def test_no_changes(self, eval_mod):
        comparison = eval_mod.ComparisonResult(
            previous_file="/prev/report.json",
            previous_timestamp="2026-07-10T12:00:00",
            regressions=[],
            improvements=[],
            unchanged=["em-dash", "staccato"],
        )
        output = eval_mod.format_comparison_summary(comparison)
        assert "No regressions or improvements detected" in output
        assert "UNCHANGED (2)" in output
