"""Tests for sync-memory-to-obsidian.py."""

from __future__ import annotations

import importlib.util
import sys
import textwrap
import time
from pathlib import Path
from types import ModuleType

import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def sync_mod() -> ModuleType:
    """Import the sync script as a module via importlib."""
    script = Path(__file__).resolve().parent.parent / "memory" / "scripts" / "sync-memory-to-obsidian.py"
    spec = importlib.util.spec_from_file_location("sync_memory", script)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sync_memory"] = mod
    spec.loader.exec_module(mod)
    return mod


def _make_memory_file(
    directory: Path,
    name: str = "test-mem.md",
    frontmatter: dict | None = None,
    body: str = "Body content here.\n",
) -> Path:
    """Helper to create a memory file with frontmatter."""
    import yaml as _yaml

    if frontmatter is None:
        frontmatter = {
            "name": "test-mem",
            "description": "A test memory",
            "metadata": {"type": "feedback"},
        }
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    fm_text = _yaml.dump(frontmatter, default_flow_style=False, sort_keys=False)
    path.write_text(f"---\n{fm_text}---\n{body}", encoding="utf-8")
    return path


@pytest.fixture()
def mem_tree(tmp_path: Path):
    """Create a mock ~/.claude/projects layout and return paths."""
    cc_dir = tmp_path / "cc-projects"
    vault = tmp_path / "vault"
    output = vault / "Claude-Memory"
    output.mkdir(parents=True)

    class Paths:
        cc_memory_dir = cc_dir
        obsidian_vault = vault
        output_dir = output
        last_sync = output / ".last-sync"
        lock_dir = output / ".sync-lock"

    return Paths()


# ---------------------------------------------------------------------------
# T004 sanity: module loads
# ---------------------------------------------------------------------------

def test_module_loads(sync_mod: ModuleType) -> None:
    assert hasattr(sync_mod, "setup_logging")
    assert hasattr(sync_mod, "SyncLock")


# ---------------------------------------------------------------------------
# Lock tests
# ---------------------------------------------------------------------------

def test_lock_acquire_release(sync_mod: ModuleType, tmp_path: Path) -> None:
    lock_dir = tmp_path / ".sync-lock"
    lock = sync_mod.SyncLock(lock_dir)
    assert lock.acquire()
    assert lock_dir.is_dir()
    lock.release()
    assert not lock_dir.exists()


def test_lock_prevents_double_acquire(sync_mod: ModuleType, tmp_path: Path) -> None:
    lock_dir = tmp_path / ".sync-lock"
    lock1 = sync_mod.SyncLock(lock_dir)
    lock2 = sync_mod.SyncLock(lock_dir)
    assert lock1.acquire()
    assert not lock2.acquire()
    lock1.release()


def test_lock_stale_cleanup(sync_mod: ModuleType, tmp_path: Path) -> None:
    lock_dir = tmp_path / ".sync-lock"
    lock_dir.mkdir()
    old_time = time.time() - 120
    import os
    os.utime(lock_dir, (old_time, old_time))

    lock = sync_mod.SyncLock(lock_dir)
    assert lock.acquire()
    lock.release()


def test_lock_context_manager(sync_mod: ModuleType, tmp_path: Path) -> None:
    lock_dir = tmp_path / ".sync-lock"
    lock = sync_mod.SyncLock(lock_dir)
    lock.acquire()
    with lock:
        assert lock_dir.is_dir()
    assert not lock_dir.exists()


# ---------------------------------------------------------------------------
# T010: Foundational function tests
# ---------------------------------------------------------------------------

class TestParseMemoryFile:
    def test_round_trip(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "test", "description": "A test", "metadata": {"type": "user"}}
        path = _make_memory_file(tmp_path, frontmatter=fm, body="Hello world.\n")
        result = sync_mod.parse_memory_file(path)
        assert result is not None
        parsed_fm, body = result
        assert parsed_fm["name"] == "test"
        assert parsed_fm["description"] == "A test"
        assert "Hello world." in body

    def test_write_round_trip(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "rtt", "description": "round-trip test", "metadata": {"type": "feedback"}}
        path = tmp_path / "rtt.md"
        sync_mod.write_memory_file(path, fm, "Some body.\n")
        result = sync_mod.parse_memory_file(path)
        assert result is not None
        parsed_fm, body = result
        assert parsed_fm["name"] == "rtt"
        assert "Some body." in body

    def test_malformed_yaml(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        path = tmp_path / "bad.md"
        path.write_text("---\nname: [invalid yaml\n---\nBody\n", encoding="utf-8")
        assert sync_mod.parse_memory_file(path) is None

    def test_no_frontmatter(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        path = tmp_path / "nofm.md"
        path.write_text("Just a plain file.\n", encoding="utf-8")
        assert sync_mod.parse_memory_file(path) is None

    def test_special_characters(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "special", "description": "Handles 'quotes' & \"doubles\""}
        path = _make_memory_file(tmp_path, frontmatter=fm, body="Body.\n")
        result = sync_mod.parse_memory_file(path)
        assert result is not None
        assert result[0]["description"] == "Handles 'quotes' & \"doubles\""


class TestExtractProjectName:
    @pytest.mark.parametrize("dir_name,expected", [
        ("-Users-rhuss-Work-projects-kagenti", "kagenti"),
        ("-Users-rhuss-Development-context-engineering-cc-memory", "cc-memory"),
        ("-Users-rhuss-Development-context-engineering-cc-blog", "cc-blog"),
        ("-home-user-projects-my-app", "my-app"),
        ("-Users-rhuss-src-quick-tool", "quick-tool"),
    ])
    def test_extraction(self, sync_mod: ModuleType, tmp_path: Path, dir_name: str, expected: str) -> None:
        # Empty root: the directory does not exist, so the key heuristic applies.
        assert sync_mod.extract_project_name(dir_name, root=tmp_path) == expected

    def test_fallback_single_segment(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        result = sync_mod.extract_project_name("-Development", root=tmp_path)
        assert result != ""


def _git_repo(path: Path) -> Path:
    (path / ".git").mkdir(parents=True)
    return path


class TestExtractProjectNameFromDirectory:
    """When the encoded key resolves to a real directory, its git repo names the project."""

    def test_repo_inside_hyphenated_group_folder(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        # Key alone suggests "sdlc-agent-eval-harness" ("ai" is a skip segment).
        _git_repo(tmp_path / "Users/roland/Projects/upstream/ai-sdlc/agent-eval-harness")
        key = "-Users-roland-Projects-upstream-ai-sdlc-agent-eval-harness"
        assert sync_mod.extract_project_name(key, root=tmp_path) == "agent-eval-harness"

    def test_repo_named_like_its_group_folder(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        _git_repo(tmp_path / "Users/roland/Projects/upstream/corgi/corgi")
        key = "-Users-roland-Projects-upstream-corgi-corgi"
        assert sync_mod.extract_project_name(key, root=tmp_path) == "corgi"

    def test_backtracks_from_misleading_prefix(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        # tools/cc/deck also encodes as "...tools-cc-deck" but leads nowhere.
        (tmp_path / "Users/roland/Projects/tools/cc/deck").mkdir(parents=True)
        _git_repo(tmp_path / "Users/roland/Projects/tools/cc-deck/cc-deck")
        key = "-Users-roland-Projects-tools-cc-deck-cc-deck"
        assert sync_mod.extract_project_name(key, root=tmp_path) == "cc-deck"

    def test_worktree_counts_as_main_repo(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        repo = _git_repo(tmp_path / "Users/roland/Projects/haus/server-setup")
        admin = repo / ".git/worktrees/005-emergency-pi"
        admin.mkdir(parents=True)
        wt = repo / ".claude/worktrees/005-emergency-pi"
        wt.mkdir(parents=True)
        (wt / ".git").write_text(f"gitdir: {admin}\n", encoding="utf-8")
        key = "-Users-roland-Projects-haus-server-setup--claude-worktrees-005-emergency-pi"
        assert sync_mod.extract_project_name(key, root=tmp_path) == "server-setup"

    def test_subdirectory_belongs_to_its_repo(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        repo = _git_repo(tmp_path / "Users/roland/Projects/haus/server-setup")
        (repo / "resources").mkdir()
        key = "-Users-roland-Projects-haus-server-setup-resources"
        assert sync_mod.extract_project_name(key, root=tmp_path) == "server-setup"

    def test_folder_outside_any_repo_uses_its_own_name(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        (tmp_path / "Users/roland/Projects/plugins/cc-spex").mkdir(parents=True)
        key = "-Users-roland-Projects-plugins"
        assert sync_mod.extract_project_name(key, root=tmp_path) == "plugins"

    def test_whitespace_in_folder_name_becomes_hyphen(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        # The name doubles as an Obsidian tag, which cannot contain spaces.
        (tmp_path / "Users/roland/Projects/private/Budapest 2026").mkdir(parents=True)
        key = "-Users-roland-Projects-private-Budapest-2026"
        assert sync_mod.extract_project_name(key, root=tmp_path) == "Budapest-2026"


class TestFindChangedFiles:
    def test_full_sync_no_last_sync(self, sync_mod: ModuleType, mem_tree) -> None:
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "a.md")
        _make_memory_file(proj, "b.md")
        _make_memory_file(proj, "MEMORY.md")
        found = sync_mod.find_changed_files(mem_tree.cc_memory_dir, mem_tree.last_sync)
        names = {f.name for f in found}
        assert "a.md" in names
        assert "b.md" in names
        assert "MEMORY.md" not in names

    def test_incremental_sync(self, sync_mod: ModuleType, mem_tree) -> None:
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        old = _make_memory_file(proj, "old.md")
        mem_tree.last_sync.touch()
        import time as _t
        _t.sleep(0.05)
        _make_memory_file(proj, "new.md")
        found = sync_mod.find_changed_files(mem_tree.cc_memory_dir, mem_tree.last_sync)
        names = {f.name for f in found}
        assert "new.md" in names
        assert "old.md" not in names

    def test_empty_dir(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        assert sync_mod.find_changed_files(tmp_path / "nonexistent", tmp_path / ".last-sync") == []


class TestSanitizeFilename:
    def test_preserves_underscores(self, sync_mod: ModuleType) -> None:
        assert sync_mod.sanitize_filename("my_file_name.md") == "my_file_name.md"

    def test_strips_special(self, sync_mod: ModuleType) -> None:
        assert sync_mod.sanitize_filename("he llo!@#.md") == "hello.md"


class TestIsValidTransition:
    def test_active_to_questioned(self, sync_mod: ModuleType) -> None:
        assert sync_mod.is_valid_transition("active", "questioned")

    def test_questioned_to_active(self, sync_mod: ModuleType) -> None:
        assert sync_mod.is_valid_transition("questioned", "active")

    def test_invalid_active_to_retired(self, sync_mod: ModuleType) -> None:
        assert not sync_mod.is_valid_transition("active", "retired")

    def test_invalid_same(self, sync_mod: ModuleType) -> None:
        assert not sync_mod.is_valid_transition("active", "active")


# ---------------------------------------------------------------------------
# T016: Phase 3 tests
# ---------------------------------------------------------------------------

class TestTransformFrontmatter:
    def test_basic_fields(self, sync_mod: ModuleType) -> None:
        fm = {"name": "my-mem", "description": "A test", "metadata": {"type": "feedback"}}
        out = sync_mod.transform_frontmatter(fm, "cc-memory")
        assert out["tags"] == ["claude-memory", "cc-memory"]
        assert out["project"] == "cc-memory"
        assert out["memory-type"] == "feedback"
        assert out["source"] == "claude-code"
        assert out["status"] == "active"
        assert out["name"] == "my-mem"
        assert out["aliases"] == ["my-mem"]
        assert out["description"] == "A test"
        assert out["cssclasses"] == ["claude-memory"]
        assert "date-created" in out
        assert "synced" in out

    def test_top_level_type(self, sync_mod: ModuleType) -> None:
        fm = {"name": "x", "type": "user"}
        out = sync_mod.transform_frontmatter(fm, "proj")
        assert out["memory-type"] == "user"

    def test_missing_type_defaults_unknown(self, sync_mod: ModuleType) -> None:
        fm = {"name": "x"}
        out = sync_mod.transform_frontmatter(fm, "proj")
        assert out["memory-type"] == "unknown"

    def test_preserves_lifecycle_fields(self, sync_mod: ModuleType) -> None:
        fm = {
            "name": "lc",
            "status": "questioned",
            "last-validated": "2026-01-01",
            "superseded-by": "new-mem",
            "questioned-reason": "stale",
            "referenced-count": 5,
            "last-referenced": "2026-06-01",
            "contexts": ["debugging", "testing"],
        }
        out = sync_mod.transform_frontmatter(fm, "proj")
        assert out["status"] == "questioned"
        assert out["last-validated"] == "2026-01-01"
        assert out["superseded-by"] == "[[new-mem]]"
        assert out["questioned-reason"] == "stale"
        assert out["referenced-count"] == 5
        assert out["last-referenced"] == "2026-06-01"
        assert out["contexts"] == ["debugging", "testing"]

    def test_no_name_omits_aliases(self, sync_mod: ModuleType) -> None:
        fm = {"description": "no name"}
        out = sync_mod.transform_frontmatter(fm, "proj")
        assert "name" not in out
        assert "aliases" not in out

    def test_date_created_preserved(self, sync_mod: ModuleType) -> None:
        fm = {"name": "x", "date-created": "2025-01-15"}
        out = sync_mod.transform_frontmatter(fm, "proj")
        assert out["date-created"] == "2025-01-15"


class TestInjectWikilinks:
    def test_replaces_matching_title(self, sync_mod: ModuleType) -> None:
        body = "This mentions Kubernetes basics in the text.\n"
        out = sync_mod.inject_wikilinks(body, ["Kubernetes basics"])
        assert "[[Kubernetes basics]]" in out
        assert "## Related" in out
        assert "- [[Kubernetes basics]]" in out

    def test_no_matches_returns_unchanged(self, sync_mod: ModuleType) -> None:
        body = "Nothing to link here.\n"
        out = sync_mod.inject_wikilinks(body, ["unrelated"])
        assert out == body

    def test_empty_titles_returns_unchanged(self, sync_mod: ModuleType) -> None:
        body = "Some body.\n"
        assert sync_mod.inject_wikilinks(body, []) == body

    def test_replaces_only_first_occurrence(self, sync_mod: ModuleType) -> None:
        body = "Python and Python again.\n"
        out = sync_mod.inject_wikilinks(body, ["Python"])
        assert out.count("[[Python]]") == 2  # 1 in body + 1 in Related section

    def test_multiple_titles(self, sync_mod: ModuleType) -> None:
        body = "Uses Docker and Kubernetes for deployment.\n"
        out = sync_mod.inject_wikilinks(body, ["Docker", "Kubernetes"])
        assert "[[Docker]]" in out
        assert "[[Kubernetes]]" in out
        assert "## Related" in out


class TestCollectVaultTitles:
    def test_scans_directories(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        scan = tmp_path / "notes"
        scan.mkdir()
        (scan / "Topic A.md").write_text("content")
        (scan / "Topic B.md").write_text("content")
        titles = sync_mod._collect_vault_titles(tmp_path, ["notes"])
        assert "Topic A" in titles
        assert "Topic B" in titles

    def test_missing_dir_skipped(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        titles = sync_mod._collect_vault_titles(tmp_path, ["nonexistent"])
        assert titles == []


class TestSyncFile:
    def test_end_to_end(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        src_dir = tmp_path / "source"
        src = _make_memory_file(
            src_dir,
            frontmatter={"name": "test-sync", "description": "e2e test", "metadata": {"type": "user"}},
            body="Test body content.\n",
        )
        out_dir = tmp_path / "output"
        out_dir.mkdir()

        ok = sync_mod.sync_file(src, out_dir, "my-project", [])
        assert ok

        output_file = out_dir / "my-project" / "test-mem.md"
        assert output_file.exists()
        text = output_file.read_text()
        assert "tags:" in text
        assert "my-project" in text
        assert "Test body content." in text

    def test_malformed_file_returns_false(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        bad = tmp_path / "bad.md"
        bad.write_text("no frontmatter here")
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        assert not sync_mod.sync_file(bad, out_dir, "proj", [])


class TestSubdirectoryMemories:
    """Memories grouped in subfolders (memory/<topic>/x.md) are first-class memories."""

    def test_find_changed_files_includes_subdirs(self, sync_mod: ModuleType, mem_tree) -> None:
        mem = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(mem, "top.md")
        _make_memory_file(mem / "3d-druck", "nested.md")
        _make_memory_file(mem / "3d-druck" / "deeper", "deepest.md")
        found = sync_mod.find_changed_files(mem_tree.cc_memory_dir, mem_tree.last_sync)
        assert {f.name for f in found} == {"top.md", "nested.md", "deepest.md"}

    def test_find_changed_files_skips_hidden_dirs_and_indexes(self, sync_mod: ModuleType, mem_tree) -> None:
        mem = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(mem / "topic", "keep.md")
        _make_memory_file(mem / "topic", "MEMORY.md")
        _make_memory_file(mem / ".trash", "gone.md")
        found = sync_mod.find_changed_files(mem_tree.cc_memory_dir, mem_tree.last_sync)
        assert {f.name for f in found} == {"keep.md"}

    def test_split_memory_path(self, sync_mod: ModuleType, mem_tree) -> None:
        mem = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        top = _make_memory_file(mem, "top.md")
        nested = _make_memory_file(mem / "3d-druck", "nested.md")
        assert sync_mod.split_memory_path(top, mem_tree.cc_memory_dir) == ("-Users-test-proj", Path("."))
        assert sync_mod.split_memory_path(nested, mem_tree.cc_memory_dir) == ("-Users-test-proj", Path("3d-druck"))

    def test_sync_file_preserves_subdir(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        src = _make_memory_file(tmp_path / "src" / "3d-druck", "pla.md")
        out_dir = tmp_path / "output"
        out_dir.mkdir()
        assert sync_mod.sync_file(src, out_dir, "priv", [], subdir=Path("3d-druck"))
        assert (out_dir / "priv" / "3d-druck" / "pla.md").exists()

    def test_generate_moc_lists_nested_notes(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "output"
        _make_memory_file(out / "priv", "top.md", frontmatter={"name": "top", "description": "Top level"})
        _make_memory_file(out / "priv" / "3d-druck", "pla.md", frontmatter={
            "name": "pla", "description": "PLA settings",
        })
        sync_mod.generate_moc(out)
        text = (out / "MOC-Claude-Memory.md").read_text()
        section = text.split("## priv", 1)[1].split("\n## ", 1)[0]
        assert "[[top]]" in section
        assert "[[pla]] - PLA settings" in section

    def test_main_syncs_subdir_memories(self, sync_mod: ModuleType, mem_tree, monkeypatch, tmp_path: Path) -> None:
        home = tmp_path / "home"
        home.mkdir()
        monkeypatch.setenv("HOME", str(home))
        monkeypatch.setattr(sync_mod, "LOG_DIR", tmp_path / "logs")
        monkeypatch.setattr(sync_mod, "CC_MEMORY_DIR", mem_tree.cc_memory_dir)
        monkeypatch.setattr(sync_mod, "OBSIDIAN_VAULT", mem_tree.obsidian_vault)
        monkeypatch.setattr(sync_mod, "OUTPUT_DIR", mem_tree.output_dir)
        monkeypatch.setattr(sync_mod, "LAST_SYNC_FILE", mem_tree.last_sync)
        monkeypatch.setattr(sync_mod, "LOCK_DIR_PATH", mem_tree.lock_dir)
        mem = mem_tree.cc_memory_dir / "-Users-test-Work-priv" / "memory"
        _make_memory_file(mem, "top.md")
        _make_memory_file(mem / "3d-druck", "pla.md", frontmatter={"name": "pla", "description": "PLA"})

        assert sync_mod.main() == 0

        proj_out = mem_tree.output_dir / sync_mod.extract_project_name("-Users-test-Work-priv")
        assert (proj_out / "top.md").exists()
        assert (proj_out / "3d-druck" / "pla.md").exists()
        assert not (mem_tree.output_dir / "memory").exists()
        assert "[[pla]]" in (mem_tree.output_dir / "MOC-Claude-Memory.md").read_text()


class TestPhaseIsolation:
    def test_main_skips_in_safe_mode(self, sync_mod: ModuleType, monkeypatch) -> None:
        monkeypatch.setenv("CLAUDE_CODE_SAFE_MODE", "1")
        assert sync_mod.main() == 0

    def test_main_skips_in_simple_mode(self, sync_mod: ModuleType, monkeypatch) -> None:
        monkeypatch.setenv("CLAUDE_CODE_SIMPLE", "1")
        assert sync_mod.main() == 0

    def test_main_fails_without_vault(self, sync_mod: ModuleType, monkeypatch, tmp_path: Path) -> None:
        monkeypatch.delenv("CLAUDE_CODE_SAFE_MODE", raising=False)
        monkeypatch.delenv("CLAUDE_CODE_SIMPLE", raising=False)
        monkeypatch.setattr(sync_mod, "OBSIDIAN_VAULT", tmp_path / "nonexistent")
        assert sync_mod.main() == 1


# ---------------------------------------------------------------------------
# T023: Phase 4 tests - Activation tracking & staleness
# ---------------------------------------------------------------------------

class TestDetectActiveProjects:
    def test_finds_active(self, sync_mod: ModuleType, mem_tree) -> None:
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "a.md")
        active = sync_mod.detect_active_projects(mem_tree.cc_memory_dir, mem_tree.last_sync)
        assert len(active) == 1

    def test_no_active_after_sync(self, sync_mod: ModuleType, mem_tree) -> None:
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "a.md")
        mem_tree.last_sync.touch()
        import time as _t
        _t.sleep(0.05)
        active = sync_mod.detect_active_projects(mem_tree.cc_memory_dir, mem_tree.last_sync)
        assert len(active) == 0


class TestUpdateActivationFields:
    def test_increments_count(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "t", "referenced-count": 3, "last-referenced": "2026-01-01"}
        path = _make_memory_file(tmp_path, frontmatter=fm)
        sync_mod.update_activation_fields(path)
        result = sync_mod.parse_memory_file(path)
        assert result is not None
        assert result[0]["referenced-count"] == 4

    def test_creates_fields_if_missing(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "t", "description": "no refs yet"}
        path = _make_memory_file(tmp_path, frontmatter=fm)
        sync_mod.update_activation_fields(path)
        result = sync_mod.parse_memory_file(path)
        assert result is not None
        assert result[0]["referenced-count"] == 1
        assert "last-referenced" in result[0]


class TestTrackActivation:
    def test_tracks_active_memories(self, sync_mod: ModuleType, mem_tree) -> None:
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "a.md", frontmatter={"name": "a", "status": "active"})
        _make_memory_file(proj, "b.md", frontmatter={"name": "b", "status": "questioned"})
        result = sync_mod.track_activation(mem_tree.cc_memory_dir, mem_tree.last_sync)
        assert "1 memories activation-tracked" in result

    def test_skips_questioned(self, sync_mod: ModuleType, mem_tree) -> None:
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "q.md", frontmatter={"name": "q", "status": "questioned"})
        result = sync_mod.track_activation(mem_tree.cc_memory_dir, mem_tree.last_sync)
        assert result == ""


class TestFlagMemoryQuestioned:
    def test_valid_transition(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "t", "status": "active"}
        path = _make_memory_file(tmp_path, frontmatter=fm)
        assert sync_mod.flag_memory_questioned(path, "stale")
        result = sync_mod.parse_memory_file(path)
        assert result[0]["status"] == "questioned"
        assert result[0]["questioned-reason"] == "stale"

    def test_invalid_transition(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "t", "status": "questioned"}
        path = _make_memory_file(tmp_path, frontmatter=fm)
        assert not sync_mod.flag_memory_questioned(path, "stale")


class TestCheckStaleness:
    def test_flags_old_memories(self, sync_mod: ModuleType, mem_tree, monkeypatch) -> None:
        monkeypatch.setattr(sync_mod, "STALENESS_VALIDATION_DAYS", 90)
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "old.md", frontmatter={
            "name": "old", "status": "active", "last-validated": "2025-01-01",
        })
        count = sync_mod.check_staleness(mem_tree.cc_memory_dir)
        assert count == 1
        result = sync_mod.parse_memory_file(proj / "old.md")
        assert result[0]["status"] == "questioned"

    def test_skips_recent(self, sync_mod: ModuleType, mem_tree, monkeypatch) -> None:
        monkeypatch.setattr(sync_mod, "STALENESS_VALIDATION_DAYS", 90)
        from datetime import date as _date
        recent = _date.today().isoformat()
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "new.md", frontmatter={
            "name": "new", "status": "active", "last-validated": recent,
        })
        count = sync_mod.check_staleness(mem_tree.cc_memory_dir)
        assert count == 0

    def test_active_protection(self, sync_mod: ModuleType, mem_tree, monkeypatch) -> None:
        monkeypatch.setattr(sync_mod, "STALENESS_ACTIVE_PROTECTION_DAYS", 30)
        from datetime import date as _date
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "ref.md", frontmatter={
            "name": "ref", "status": "active",
            "last-validated": "2025-01-01",
            "last-referenced": _date.today().isoformat(),
        })
        count = sync_mod.check_staleness(mem_tree.cc_memory_dir)
        assert count == 0


class TestCheckProjectActivity:
    def test_flags_inactive_project(self, sync_mod: ModuleType, mem_tree, monkeypatch) -> None:
        monkeypatch.setattr(sync_mod, "PROJECT_INACTIVITY_DAYS", 0)
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        path = _make_memory_file(proj, "a.md", frontmatter={"name": "a", "status": "active"})
        import os as _os
        old_time = time.time() - 200
        _os.utime(path, (old_time, old_time))
        count = sync_mod.check_project_activity(mem_tree.cc_memory_dir)
        assert count == 1

    def test_skips_active_project(self, sync_mod: ModuleType, mem_tree, monkeypatch) -> None:
        monkeypatch.setattr(sync_mod, "PROJECT_INACTIVITY_DAYS", 365)
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "a.md", frontmatter={"name": "a", "status": "active"})
        count = sync_mod.check_project_activity(mem_tree.cc_memory_dir)
        assert count == 0


# ---------------------------------------------------------------------------
# T031: Phase 5 tests - MOC, Knowledge, Distillation
# ---------------------------------------------------------------------------

class TestGenerateMoc:
    def test_groups_by_project(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "output"
        proj_a = out / "project-a"
        proj_b = out / "project-b"
        _make_memory_file(proj_a, "mem1.md", frontmatter={
            "name": "mem1", "description": "First memory", "memory-type": "feedback",
        })
        _make_memory_file(proj_b, "mem2.md", frontmatter={
            "name": "mem2", "description": "Second memory", "memory-type": "user",
        })
        sync_mod.generate_moc(out)
        moc = out / "MOC-Claude-Memory.md"
        assert moc.exists()
        text = moc.read_text()
        assert "## project-a" in text
        assert "## project-b" in text
        assert "[[mem1]]" in text
        assert "[[mem2]]" in text
        assert "`[feedback]`" in text
        assert "`[user]`" in text

    def test_includes_concepts_section(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "output"
        out.mkdir(parents=True)
        concepts = out / "concepts"
        _make_memory_file(concepts, "verify-before-act.md", frontmatter={
            "name": "verify-before-act",
            "description": "Read current state before acting",
            "source-count": 10,
            "membership-count": 7,
        })
        sync_mod.generate_moc(out)
        text = (out / "MOC-Claude-Memory.md").read_text()
        assert "## Concepts" in text
        assert "[[verify-before-act]]" in text
        assert "`[10 sources, 7 members]`" in text

    def test_includes_insights_section(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "output"
        out.mkdir(parents=True)
        insights = out / "insights"
        _make_memory_file(insights, "insight-cross.md", frontmatter={
            "name": "insight-cross",
            "description": "Cross-project finding",
            "source-projects": ["cc-memory", "cc-blog"],
        })
        sync_mod.generate_moc(out)
        text = (out / "MOC-Claude-Memory.md").read_text()
        assert "## Insights" in text
        assert "[[insight-cross]]" in text
        assert "cc-memory, cc-blog" in text

    def test_empty_vault(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "output"
        out.mkdir(parents=True)
        sync_mod.generate_moc(out)
        text = (out / "MOC-Claude-Memory.md").read_text()
        assert "No project memories synced yet." in text

    def test_questioned_badge(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "output"
        proj = out / "proj"
        _make_memory_file(proj, "q.md", frontmatter={
            "name": "q", "description": "Questionable",
            "status": "questioned", "questioned-reason": "stale",
        })
        sync_mod.generate_moc(out)
        text = (out / "MOC-Claude-Memory.md").read_text()
        assert "`[questioned: stale]`" in text


class TestParseConceptMembership:
    def test_extracts_projects(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        concept = tmp_path / "verify.md"
        concept.write_text(textwrap.dedent("""\
            ---
            name: verify-before-act
            ---

            ## Membership

            - `cc-memory/feedback_verify_state.md` -- always check first
            - `cc-blog/feedback_check_build.md` -- verify build status
            - `kagenti/feedback_test_first.md` -- run tests

            ## Evolution
            Some history.
        """), encoding="utf-8")
        projects = sync_mod.parse_concept_membership(concept)
        assert projects == ["cc-blog", "cc-memory", "kagenti"]

    def test_empty_membership(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        concept = tmp_path / "empty.md"
        concept.write_text("---\nname: empty\n---\n\nNo membership section.\n", encoding="utf-8")
        assert sync_mod.parse_concept_membership(concept) == []


class TestParseInsightProjects:
    def test_extracts_projects(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        insight = _make_memory_file(tmp_path, "insight.md", frontmatter={
            "name": "cross-insight",
            "source-projects": ["cc-memory", "cc-blog"],
        })
        projects = sync_mod.parse_insight_projects(insight)
        assert projects == ["cc-memory", "cc-blog"]

    def test_missing_field(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        insight = _make_memory_file(tmp_path, "no-sp.md", frontmatter={"name": "x"})
        assert sync_mod.parse_insight_projects(insight) == []


class TestBuildKnowledgeEntries:
    def test_builds_per_project(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "vault"
        concepts = out / "concepts"
        concepts.mkdir(parents=True)

        concept_file = concepts / "verify-before-act.md"
        concept_file.write_text(textwrap.dedent("""\
            ---
            name: verify-before-act
            description: Read current state before acting
            ---

            ## Membership

            - `cc-memory/feedback_verify.md` -- verify first
            - `cc-blog/feedback_check.md` -- check build
        """), encoding="utf-8")

        km = sync_mod.build_knowledge_entries(out)
        assert "cc-memory" in km
        assert "cc-blog" in km
        assert "verify-before-act" in km["cc-memory"]

    def test_includes_insights(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "vault"
        insights = out / "insights"
        _make_memory_file(insights, "insight-x.md", frontmatter={
            "name": "insight-x",
            "description": "Cross finding",
            "source-projects": ["cc-memory"],
        })
        km = sync_mod.build_knowledge_entries(out)
        assert "cc-memory" in km
        assert "insight-x" in km["cc-memory"]

    def test_concept_with_triggers(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "vault"
        concepts = out / "concepts"
        concepts.mkdir(parents=True)

        concept_file = concepts / "verify-before-act.md"
        concept_file.write_text(textwrap.dedent("""\
            ---
            name: verify-before-act
            description: Read current state before acting
            triggers: verify, check state, read before write
            ---

            ## Membership

            - `cc-memory/feedback_verify.md` -- verify first
        """), encoding="utf-8")

        km = sync_mod.build_knowledge_entries(out)
        assert "cc-memory" in km
        entry = km["cc-memory"]
        assert "| Trigger: verify, check state, read before write" in entry

    def test_concept_without_triggers(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "vault"
        concepts = out / "concepts"
        concepts.mkdir(parents=True)

        concept_file = concepts / "no-trigger.md"
        concept_file.write_text(textwrap.dedent("""\
            ---
            name: no-trigger
            description: No trigger field
            ---

            ## Membership

            - `cc-memory/feedback_x.md` -- x
        """), encoding="utf-8")

        km = sync_mod.build_knowledge_entries(out)
        assert "cc-memory" in km
        entry = km["cc-memory"]
        assert "| Trigger:" not in entry
        assert "no-trigger" in entry

    def test_trigger_entry_format(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "vault"
        concepts = out / "concepts"
        concepts.mkdir(parents=True)

        concept_file = concepts / "search-first.md"
        concept_file.write_text(textwrap.dedent("""\
            ---
            name: search-first
            description: Search before creating
            triggers: search, lookup, find existing
            ---

            ## Membership

            - `cc-memory/feedback_search.md` -- search
        """), encoding="utf-8")

        km = sync_mod.build_knowledge_entries(out)
        entry = km["cc-memory"]
        assert entry.startswith("- [search-first](")
        assert "| Trigger: search, lookup, find existing\n" in entry

    def test_skips_retired_concepts(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        out = tmp_path / "vault"
        concepts = out / "concepts"
        concept_file = _make_memory_file(concepts, "old.md", frontmatter={
            "name": "old-concept", "description": "Retired", "status": "retired",
        })
        concept_file.write_text(
            concept_file.read_text() + "\n## Membership\n\n- `proj/mem.md` -- old\n",
            encoding="utf-8",
        )
        km = sync_mod.build_knowledge_entries(out)
        assert "proj" not in km


class TestWriteKnowledgeSection:
    def test_creates_new(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        md = tmp_path / "MEMORY.md"
        md.write_text("# Memories\n\nSome content.\n", encoding="utf-8")
        entries = "- [concept](path) -- description\n"
        sync_mod.write_knowledge_section(md, entries)
        text = md.read_text()
        assert "## Knowledge" in text
        assert "- [concept](path)" in text
        assert "# Memories" in text

    def test_replaces_existing(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        md = tmp_path / "MEMORY.md"
        md.write_text("# Memories\n\n## Knowledge\n\n- [old](old) -- old entry\n", encoding="utf-8")
        entries = "- [new](new) -- new entry\n"
        sync_mod.write_knowledge_section(md, entries)
        text = md.read_text()
        assert "- [new](new)" in text
        assert "- [old](old)" not in text

    def test_creates_file_if_missing(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        md = tmp_path / "sub" / "MEMORY.md"
        entries = "- [x](y) -- z\n"
        sync_mod.write_knowledge_section(md, entries)
        assert md.exists()
        assert "## Knowledge" in md.read_text()

    def test_no_write_if_unchanged(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        md = tmp_path / "MEMORY.md"
        entries = "- [c](p) -- d\n"
        sync_mod.write_knowledge_section(md, entries)
        mtime1 = md.stat().st_mtime
        import time as _t
        _t.sleep(0.05)
        sync_mod.write_knowledge_section(md, entries)
        mtime2 = md.stat().st_mtime
        assert mtime1 == mtime2


class TestRefreshAllKnowledgeIndexes:
    def test_writes_to_project_memory(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        cc_dir = tmp_path / "cc"
        proj = cc_dir / "-Users-test-cc-memory" / "memory"
        _make_memory_file(proj, "a.md")

        vault = tmp_path / "vault"
        concepts = vault / "concepts"
        concept = concepts / "test-concept.md"
        concepts.mkdir(parents=True)
        concept.write_text(textwrap.dedent("""\
            ---
            name: test-concept
            description: A test concept
            ---

            ## Membership

            - `cc-memory/feedback_x.md` -- x
        """), encoding="utf-8")

        sync_mod.refresh_all_knowledge_indexes(cc_dir, vault)
        memory_md = proj / "MEMORY.md"
        assert memory_md.exists()
        assert "test-concept" in memory_md.read_text()

    def test_matches_project_names_case_insensitively(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        # Concept members keep older vault folder names ("openshell", "Blog"),
        # while the project now resolves to its real directory ("OpenShell", "blog").
        cc_dir = tmp_path / "cc"
        proj = cc_dir / "-Users-test-OpenShell" / "memory"
        _make_memory_file(proj, "a.md")

        vault = tmp_path / "vault"
        concepts = vault / "concepts"
        concepts.mkdir(parents=True)
        (concepts / "case-concept.md").write_text(textwrap.dedent("""\
            ---
            name: case-concept
            description: Member listed under a lowercase project
            ---

            ## Membership

            - `openshell/feedback_x.md` -- x
        """), encoding="utf-8")

        sync_mod.refresh_all_knowledge_indexes(cc_dir, vault)
        memory_md = proj / "MEMORY.md"
        assert memory_md.exists()
        assert "case-concept" in memory_md.read_text()

    def test_case_variants_list_an_entry_once(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        cc_dir = tmp_path / "cc"
        proj = cc_dir / "-Users-test-blog" / "memory"
        _make_memory_file(proj, "a.md")

        vault = tmp_path / "vault"
        concepts = vault / "concepts"
        concepts.mkdir(parents=True)
        (concepts / "voice.md").write_text(textwrap.dedent("""\
            ---
            name: voice
            description: Members under two spellings of one project
            ---

            ## Membership

            - `Blog/feedback_a.md` -- a
            - `blog/feedback_b.md` -- b
        """), encoding="utf-8")

        sync_mod.refresh_all_knowledge_indexes(cc_dir, vault)
        text = (proj / "MEMORY.md").read_text()
        assert text.count("[voice]") == 1


class TestCheckDistillation:
    def test_suggests_when_threshold_met(self, sync_mod: ModuleType, mem_tree, monkeypatch, tmp_path: Path) -> None:
        monkeypatch.setattr(sync_mod, "DISTILLATION_THRESHOLD", 2)
        monkeypatch.setattr(sync_mod, "OUTPUT_DIR", mem_tree.output_dir)
        global_mem = tmp_path / "global-MEMORY.md"
        monkeypatch.setattr(sync_mod.Path, "home", lambda: tmp_path)
        (tmp_path / ".claude").mkdir()
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "a.md")
        _make_memory_file(proj, "b.md")
        _make_memory_file(proj, "c.md")
        sync_mod.check_distillation_needed(mem_tree.cc_memory_dir)
        global_memory = tmp_path / ".claude" / "MEMORY.md"
        assert global_memory.exists()
        assert "Distillation suggested" in global_memory.read_text()

    def test_no_suggestion_below_threshold(self, sync_mod: ModuleType, mem_tree, monkeypatch, tmp_path: Path) -> None:
        monkeypatch.setattr(sync_mod, "DISTILLATION_THRESHOLD", 100)
        monkeypatch.setattr(sync_mod, "OUTPUT_DIR", mem_tree.output_dir)
        monkeypatch.setattr(sync_mod.Path, "home", lambda: tmp_path)
        (tmp_path / ".claude").mkdir()
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "a.md")
        sync_mod.check_distillation_needed(mem_tree.cc_memory_dir)
        global_memory = tmp_path / ".claude" / "MEMORY.md"
        assert not global_memory.exists()


# ---------------------------------------------------------------------------
# T037: Phase 6 tests - Context tagging
# ---------------------------------------------------------------------------

class TestReadContextsConfig:
    def test_returns_defaults_without_config(self, sync_mod: ModuleType, monkeypatch, tmp_path: Path) -> None:
        monkeypatch.setattr(sync_mod.Path, "home", lambda: tmp_path)
        config = sync_mod.read_contexts_config()
        assert "vocabulary" in config
        assert "skill_mapping" in config
        assert "writing" in config["vocabulary"]
        assert config["skill_mapping"]["blog:"] == "writing"

    def test_reads_config_file(self, sync_mod: ModuleType, monkeypatch, tmp_path: Path) -> None:
        monkeypatch.setattr(sync_mod.Path, "home", lambda: tmp_path)
        cfg_dir = tmp_path / ".claude" / "plugins" / "cache" / "memory-plugin-development" / "memory" / "0.3.0" / "knowledge"
        cfg_dir.mkdir(parents=True)
        cfg = cfg_dir / "config.yaml"
        cfg.write_text(textwrap.dedent("""\
            contexts:
              vocabulary:
                - coding
                - testing
              skill_mapping:
                "test:": testing
              max_tags_per_memory: 3
              max_tags_per_entry: 2
        """), encoding="utf-8")
        monkeypatch.delenv("CONTEXTS_MAX_TAGS_PER_MEMORY", raising=False)
        monkeypatch.delenv("CONTEXTS_MAX_TAGS_PER_ENTRY", raising=False)
        config = sync_mod.read_contexts_config()
        assert config["vocabulary"] == ["coding", "testing"]
        assert config["skill_mapping"]["test:"] == "testing"
        assert config["max_tags_per_memory"] == 3
        assert config["max_tags_per_entry"] == 2


class TestDetectActivityType:
    def test_from_env_var(self, sync_mod: ModuleType, monkeypatch) -> None:
        config = {
            "skill_mapping": {"blog:": "writing", "speckit-implement": "implementing"},
            "vocabulary": [],
        }
        monkeypatch.setenv("CLAUDE_SKILL_INVOCATIONS", "blog:post-reviewer,speckit-implement")
        result = sync_mod.detect_activity_type(config)
        assert result in ("writing", "implementing")
        monkeypatch.delenv("CLAUDE_SKILL_INVOCATIONS")

    def test_returns_general_when_no_skills(self, sync_mod: ModuleType, monkeypatch) -> None:
        config = {"skill_mapping": {}, "vocabulary": []}
        monkeypatch.delenv("CLAUDE_SKILL_INVOCATIONS", raising=False)
        result = sync_mod.detect_activity_type(config)
        assert result == "general"

    def test_unmapped_skills_return_general(self, sync_mod: ModuleType, monkeypatch) -> None:
        config = {"skill_mapping": {"blog:": "writing"}, "vocabulary": []}
        monkeypatch.setenv("CLAUDE_SKILL_INVOCATIONS", "unknown-skill")
        result = sync_mod.detect_activity_type(config)
        assert result == "general"
        monkeypatch.delenv("CLAUDE_SKILL_INVOCATIONS")


class TestUpdateContextsField:
    def test_adds_new_tag(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "t", "status": "active"}
        path = _make_memory_file(tmp_path, frontmatter=fm)
        config = {"vocabulary": ["debugging", "writing"], "max_tags_per_memory": 8}
        assert sync_mod.update_contexts_field(path, "debugging", config)
        result = sync_mod.parse_memory_file(path)
        assert "debugging" in result[0]["contexts"]

    def test_skips_duplicate(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "t", "contexts": ["debugging"]}
        path = _make_memory_file(tmp_path, frontmatter=fm)
        config = {"vocabulary": ["debugging"], "max_tags_per_memory": 8}
        assert not sync_mod.update_contexts_field(path, "debugging", config)

    def test_rejects_invalid_tag(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "t"}
        path = _make_memory_file(tmp_path, frontmatter=fm)
        config = {"vocabulary": ["debugging", "writing"], "max_tags_per_memory": 8}
        assert not sync_mod.update_contexts_field(path, "invalid-tag", config)

    def test_evicts_oldest_over_cap(self, sync_mod: ModuleType, tmp_path: Path) -> None:
        fm = {"name": "t", "contexts": ["a", "b", "c"]}
        path = _make_memory_file(tmp_path, frontmatter=fm)
        config = {"vocabulary": [], "max_tags_per_memory": 3}
        assert sync_mod.update_contexts_field(path, "d", config)
        result = sync_mod.parse_memory_file(path)
        assert result[0]["contexts"] == ["b", "c", "d"]


class TestTagMemoryContexts:
    def test_tags_active_memories(self, sync_mod: ModuleType, mem_tree, monkeypatch) -> None:
        monkeypatch.setenv("CLAUDE_SKILL_INVOCATIONS", "blog:post-reviewer")
        monkeypatch.setattr(sync_mod, "LAST_SYNC_FILE", mem_tree.last_sync)
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "a.md", frontmatter={"name": "a", "status": "active"})
        result = sync_mod.tag_memory_contexts(mem_tree.cc_memory_dir)
        assert "context-tagged" in result
        assert "writing" in result
        monkeypatch.delenv("CLAUDE_SKILL_INVOCATIONS")

    def test_skips_general_activity(self, sync_mod: ModuleType, mem_tree, monkeypatch) -> None:
        monkeypatch.delenv("CLAUDE_SKILL_INVOCATIONS", raising=False)
        monkeypatch.setattr(sync_mod, "LAST_SYNC_FILE", mem_tree.last_sync)
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "a.md", frontmatter={"name": "a", "status": "active"})
        result = sync_mod.tag_memory_contexts(mem_tree.cc_memory_dir)
        assert result == ""

    def test_skips_questioned(self, sync_mod: ModuleType, mem_tree, monkeypatch) -> None:
        monkeypatch.setenv("CLAUDE_SKILL_INVOCATIONS", "blog:post-reviewer")
        monkeypatch.setattr(sync_mod, "LAST_SYNC_FILE", mem_tree.last_sync)
        proj = mem_tree.cc_memory_dir / "-Users-test-proj" / "memory"
        _make_memory_file(proj, "q.md", frontmatter={"name": "q", "status": "questioned"})
        result = sync_mod.tag_memory_contexts(mem_tree.cc_memory_dir)
        assert result == ""
        monkeypatch.delenv("CLAUDE_SKILL_INVOCATIONS")
