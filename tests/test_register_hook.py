"""Registering the SessionEnd hook never damages settings.json."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "memory" / "scripts" / "register-hook.sh"
COMMAND = 'uv run "/plugins/memory/1.0/scripts/sync-memory-to-obsidian.py"'
OURS = {"matcher": "", "hooks": [{"type": "command", "command": COMMAND, "timeout": 60}]}
OTHER = {"hooks": [{"type": "command", "command": "echo bye"}]}


def register(home: Path, content: str | None, command: str = COMMAND) -> tuple[subprocess.CompletedProcess, Path]:
    settings = home / ".claude" / "settings.json"
    settings.parent.mkdir(exist_ok=True)
    if content is not None:
        settings.write_text(content)
    return subprocess.run(["bash", str(SCRIPT), command], capture_output=True, text=True,
                          env={**os.environ, "HOME": str(home)}), settings


@pytest.mark.parametrize("before", [
    {}, {"model": "opus"}, {"hooks": {}}, {"hooks": {"Stop": [OTHER]}}, {"hooks": {"SessionEnd": []}}, {"hooks": {"SessionEnd": [OTHER]}},
])
def test_adds_the_hook_and_keeps_everything_else(tmp_path, before):
    result, settings = register(tmp_path, json.dumps(before))
    assert result.returncode == 0, result.stderr
    after = json.loads(settings.read_text())
    assert after["hooks"]["SessionEnd"] == [OURS] + before.get("hooks", {}).get("SessionEnd", [])
    after["hooks"].pop("SessionEnd")
    expected = {k: v for k, v in before.items() if k != "hooks"}
    assert {k: v for k, v in after.items() if k != "hooks"} == expected
    assert after["hooks"] == {k: v for k, v in before.get("hooks", {}).items() if k != "SessionEnd"}


def test_replaces_older_versions_only(tmp_path):
    old = {"hooks": [{"type": "command", "command": "uv run /old/memory-plugin-development/scripts/sync-memory-to-obsidian.py"}]}
    prompt = {"hooks": [{"type": "prompt", "prompt": "Anything left?"}]}
    result, settings = register(tmp_path, json.dumps({"hooks": {"SessionEnd": [old, prompt, OTHER]}}))
    assert result.returncode == 0, result.stderr
    assert json.loads(settings.read_text())["hooks"]["SessionEnd"] == [OURS, prompt, OTHER]


def test_running_twice_changes_nothing(tmp_path):
    _, settings = register(tmp_path, "{}")
    first = settings.read_text()
    register(tmp_path, None)
    assert settings.read_text() == first


@pytest.mark.parametrize("broken", ["", "{ not json", "[]"])
def test_unreadable_settings_stay_as_they_are(tmp_path, broken):
    result, settings = register(tmp_path, broken)
    assert result.returncode != 0
    assert settings.read_text() == broken
    assert "settings.json" in result.stderr


def test_keeps_a_link_and_the_permissions(tmp_path):
    (tmp_path / ".claude").mkdir()
    real = tmp_path / "real.json"
    real.write_text("{}")
    real.chmod(0o600)
    (tmp_path / ".claude" / "settings.json").symlink_to(real)
    result, settings = register(tmp_path, None)
    assert result.returncode == 0, result.stderr
    assert settings.is_symlink()
    assert json.loads(real.read_text())["hooks"]["SessionEnd"] == [OURS]
    assert oct(real.stat().st_mode & 0o777) == "0o600"


def test_backup_holds_the_previous_settings(tmp_path):
    register(tmp_path, '{"model": "opus"}')
    assert json.loads((tmp_path / ".claude" / "settings.json.before-cc-memory").read_text()) == {"model": "opus"}
