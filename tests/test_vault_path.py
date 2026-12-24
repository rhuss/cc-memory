"""Every part of the plugin finds the same vault folder."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "memory" / "scripts" / "sync-memory-to-obsidian.py"


def run(home: Path, *args: str, **env: str) -> subprocess.CompletedProcess:
    base = {k: v for k, v in os.environ.items()
            if k not in ("OBSIDIAN_VAULT", "MEMORY_OUTPUT_DIR", "MEMORY_SYNC_FORCE", "CLAUDE_CODE_SIMPLE", "CLAUDE_CODE_SAFE_MODE")}
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                          env={**base, "HOME": str(home), **env})


@pytest.mark.parametrize("env, expected", [
    ({}, "claude-vault/Claude-Memory"),
    ({"OBSIDIAN_VAULT": "~/notes"}, "notes/Claude-Memory"),
    ({"MEMORY_OUTPUT_DIR": "Memories"}, "claude-vault/Memories"),
    ({"OBSIDIAN_VAULT": "~/notes", "MEMORY_OUTPUT_DIR": "Memories"}, "notes/Memories"),
    ({"OBSIDIAN_VAULT": "", "MEMORY_OUTPUT_DIR": ""}, "claude-vault/Claude-Memory"),
])
def test_output_dir_is_printed(tmp_path, env, expected):
    result = run(tmp_path, "--output-dir", **env)
    assert (result.returncode, result.stdout) == (0, f"{tmp_path / expected}\n")
    assert list(tmp_path.iterdir()) == [], "asking for the path writes nothing"


def test_sync_uses_both_settings(tmp_path):
    (tmp_path / "notes").mkdir()
    result = run(tmp_path, OBSIDIAN_VAULT=str(tmp_path / "notes"), MEMORY_OUTPUT_DIR="Memories")
    assert result.returncode == 0, result.stderr
    assert [p.name for p in (tmp_path / "notes").iterdir()] == ["Memories"]


def test_missing_vault_says_how_to_choose_one(tmp_path):
    result = run(tmp_path)
    assert result.returncode == 1
    assert str(tmp_path / "claude-vault") in result.stderr
    assert "OBSIDIAN_VAULT" in result.stderr


@pytest.mark.parametrize("args, env", [(["--force"], {}), ([], {"MEMORY_SYNC_FORCE": "1"})])
def test_force_copies_unchanged_memories_again(tmp_path, args, env):
    vault = tmp_path / "claude-vault"
    vault.mkdir()
    memories = tmp_path / ".claude" / "projects" / "-tmp-demo" / "memory"
    memories.mkdir(parents=True)
    (memories / "one.md").write_text("---\nname: one\ndescription: One\ntype: feedback\n---\nBody\n")
    assert run(tmp_path).returncode == 0
    copy = next(vault.rglob("one.md"))
    copy.unlink()
    assert run(tmp_path).returncode == 0
    assert not copy.exists(), "an unchanged memory is not copied again"
    assert run(tmp_path, *args, **env).returncode == 0
    assert copy.exists()


def test_eval_reads_the_same_vault(tmp_path):
    code = ("import importlib.util, sys; spec = importlib.util.spec_from_file_location('ev', sys.argv[1]); "
            "m = importlib.util.module_from_spec(spec); sys.modules['ev'] = m; spec.loader.exec_module(m); print(m.CONCEPTS_DIR)")
    result = subprocess.run([sys.executable, "-c", code, str(SCRIPT.with_name("eval-memory.py"))], capture_output=True, text=True,
                            env={**os.environ, "HOME": str(tmp_path), "OBSIDIAN_VAULT": "~/notes", "MEMORY_OUTPUT_DIR": "Memories"})
    assert result.stdout.strip() == str(tmp_path / "notes" / "Memories" / "concepts"), result.stderr


def test_no_personal_folder_in_the_plugin():
    files = subprocess.run(["git", "grep", "-l", "Obsidian/ro14nd"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert [f for f in files if not f.startswith(("specs/", "brainstorm/", "research/", "tests/", "docs/guide/docs/"))] == []
