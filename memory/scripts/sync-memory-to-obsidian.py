#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Sync Claude Code memory files to Obsidian vault."""

from __future__ import annotations

import logging
import os
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

logger = logging.getLogger("memory-sync")


# ---------------------------------------------------------------------------
# T002: Logging
# ---------------------------------------------------------------------------

LOG_DIR = Path.home() / ".claude" / "logs"
LOG_RETENTION_DAYS = 7


def setup_logging() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOG_DIR / f"memory-sync-{date.today().isoformat()}.log"

    handler = logging.FileHandler(log_file, encoding="utf-8")
    handler.setFormatter(logging.Formatter("[%(asctime)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)

    cutoff = time.time() - LOG_RETENTION_DAYS * 86400
    for old in LOG_DIR.glob("memory-sync-*.log"):
        try:
            if old.stat().st_mtime < cutoff:
                old.unlink()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# T003: Locking
# ---------------------------------------------------------------------------

LOCK_TIMEOUT = 60


class SyncLock:
    def __init__(self, lock_dir: Path) -> None:
        self._lock_dir = lock_dir
        self._acquired = False

    def acquire(self) -> bool:
        if self._lock_dir.is_dir():
            try:
                lock_age = time.time() - self._lock_dir.stat().st_mtime
            except OSError:
                lock_age = 0
            if lock_age > LOCK_TIMEOUT:
                try:
                    self._lock_dir.rmdir()
                except OSError:
                    pass
            else:
                return False

        try:
            self._lock_dir.mkdir(parents=False, exist_ok=False)
            self._acquired = True
            return True
        except OSError:
            return False

    def release(self) -> None:
        if self._acquired:
            try:
                self._lock_dir.rmdir()
            except OSError:
                pass
            self._acquired = False

    def __enter__(self) -> SyncLock:
        return self

    def __exit__(self, *_: object) -> None:
        self.release()


# ---------------------------------------------------------------------------
# T005: Frontmatter parsing / writing
# ---------------------------------------------------------------------------

def parse_memory_file(path: Path) -> tuple[dict, str] | None:
    text = path.read_text(encoding="utf-8")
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
        logger.warning("Frontmatter is not a mapping in %s", path)
        return None

    body = parts[2]
    if body.startswith("\n"):
        body = body[1:]

    return fm, body


def write_memory_file(path: Path, frontmatter: dict, body: str) -> None:
    fm_text = yaml.dump(frontmatter, default_flow_style=False, sort_keys=False, allow_unicode=True)
    path.write_text(f"---\n{fm_text}---\n{body}", encoding="utf-8")


# ---------------------------------------------------------------------------
# T006: Project name extraction
# ---------------------------------------------------------------------------

COMMON_SEGMENTS = frozenset({
    "Work", "Development", "projects", "priv", "src", "code",
    "repos", "context", "engineering", "ai", "personal",
    "open-source", "opensource", "tmp", "temp",
})


def _encode_segment(name: str) -> str:
    """Encode one path segment the way Claude Code encodes project paths."""
    return re.sub(r"[^A-Za-z0-9-]", "-", name)


def resolve_project_dir(dir_name: str, root: Path = Path("/")) -> Path | None:
    """Find the existing directory whose encoded path equals ``dir_name``.

    The encoding maps ``/``, ``.`` and other characters to ``-``, so it cannot
    be reversed from the key alone; walk the filesystem below ``root`` and
    backtrack when a branch stops matching. Returns None if nothing matches.
    """
    def walk(current: Path, encoded: str) -> Path | None:
        if encoded == dir_name:
            return current
        try:
            children = sorted(current.iterdir())
        except OSError:
            return None
        for child in children:
            child_encoded = f"{encoded}-{_encode_segment(child.name)}"
            if dir_name != child_encoded and not dir_name.startswith(child_encoded + "-"):
                continue
            if not child.is_dir():
                continue
            found = walk(child, child_encoded)
            if found is not None:
                return found
        return None

    return walk(root, "")


def _repo_name_dir(directory: Path, root: Path) -> Path:
    """Return the directory that names the project containing ``directory``.

    That is the enclosing git repository, with worktrees mapped to their main
    repository; a directory outside any repository names itself.
    """
    for candidate in (directory, *directory.parents):
        if candidate != root and root not in candidate.parents:
            break
        dotgit = candidate / ".git"
        if dotgit.is_dir():
            return candidate
        if dotgit.is_file():
            match = re.match(r"gitdir:\s*(.+)", dotgit.read_text(encoding="utf-8").strip())
            if match:
                gitdir = Path(match.group(1))
                if not gitdir.is_absolute():
                    gitdir = candidate / gitdir
                if gitdir.parent.name == "worktrees" and gitdir.parent.parent.name == ".git":
                    return gitdir.parent.parent.parent
            return candidate
    return directory


def extract_project_name(dir_name: str, root: Path = Path("/")) -> str:
    """Return the short project name used for vault folders and tags.

    Resolves the encoded Claude Code project key to its real directory and
    uses the repository folder name. Falls back to a key heuristic when the
    directory no longer exists on this machine.
    """
    directory = resolve_project_dir(dir_name, root)
    if directory is not None:
        project = re.sub(r"\s+", "-", _repo_name_dir(directory, root).name)
        if project:
            return project

    name = dir_name.lstrip("-")

    # Strip user home prefix
    name = re.sub(r"^Users-[^-]+-", "", name)
    name = re.sub(r"^home-[^-]+-", "", name)
    name = re.sub(r"^private-", "", name)

    parts = name.split("-")

    # Walk from end, find where project name starts
    start_idx = len(parts)
    for i in range(len(parts) - 1, -1, -1):
        if parts[i] in COMMON_SEGMENTS:
            break
        start_idx = i

    project = "-".join(parts[start_idx:])
    return project if project else parts[-1]


# ---------------------------------------------------------------------------
# T007: Find changed files
# ---------------------------------------------------------------------------

def find_changed_files(cc_memory_dir: Path, last_sync_file: Path) -> list[Path]:
    last_sync_ts = last_sync_file.stat().st_mtime if last_sync_file.exists() else 0

    results: list[Path] = []
    for mem_dir in _iter_memory_dirs(cc_memory_dir):
        for md in _iter_memory_files(mem_dir):
            if last_sync_ts == 0 or md.stat().st_mtime > last_sync_ts:
                results.append(md)
    return results


def split_memory_path(md: Path, cc_memory_dir: Path) -> tuple[str, Path]:
    """Return (project dir name, subfolder below memory/) for a memory file.

    ``<cc>/<proj>/memory/x.md`` gives ``(<proj>, Path("."))`` and
    ``<cc>/<proj>/memory/topic/x.md`` gives ``(<proj>, Path("topic"))``.
    """
    rel = md.relative_to(cc_memory_dir)
    return rel.parts[0], Path(*rel.parts[2:-1])


# ---------------------------------------------------------------------------
# T008: Sanitize filename
# ---------------------------------------------------------------------------

def sanitize_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._\-]", "", name)


# ---------------------------------------------------------------------------
# T009: Status transition validation
# ---------------------------------------------------------------------------

def is_valid_transition(old_status: str, new_status: str) -> bool:
    if old_status == "active" and new_status == "questioned":
        return True
    if old_status == "questioned" and new_status == "active":
        return True
    return False


# ---------------------------------------------------------------------------
# T015: Configuration constants
# ---------------------------------------------------------------------------

CC_MEMORY_DIR = Path.home() / ".claude" / "projects"


def vault_paths() -> tuple[Path, Path]:
    """The vault and the folder in it that belongs to this plugin.

    Environment variables win over knowledge/config.yaml. The skills and
    eval-memory.py get the same answer through --output-dir and this function.
    """
    config = {}
    try:
        data = yaml.safe_load((Path(__file__).resolve().parent.parent / "knowledge" / "config.yaml").read_text(encoding="utf-8"))
        config = data if isinstance(data, dict) else {}
    except (OSError, yaml.YAMLError):
        pass
    vault = os.environ.get("OBSIDIAN_VAULT") or config.get("vault_path") or "~/claude-vault"
    output = os.environ.get("MEMORY_OUTPUT_DIR") or config.get("output_dir") or "Claude-Memory"
    vault_dir = Path(str(vault)).expanduser()
    return vault_dir, vault_dir / str(output)


OBSIDIAN_VAULT, OUTPUT_DIR = vault_paths()
LAST_SYNC_FILE = OUTPUT_DIR / ".last-sync"
LOCK_DIR_PATH = OUTPUT_DIR / ".sync-lock"
WIKILINK_DIRS = ["04-Zettelkasten/permanent", "01-Projects"]


# ---------------------------------------------------------------------------
# T011: Frontmatter transformation
# ---------------------------------------------------------------------------

def transform_frontmatter(frontmatter: dict, project_name: str) -> dict:
    today = date.today().isoformat()

    mem_type = frontmatter.get("metadata", {}).get("type", "unknown") if isinstance(frontmatter.get("metadata"), dict) else frontmatter.get("type", "unknown")
    status = frontmatter.get("status", "active")
    name = frontmatter.get("name", "")

    out: dict = {}
    out["tags"] = ["claude-memory", project_name]
    out["project"] = project_name
    out["memory-type"] = mem_type
    out["source"] = "claude-code"
    out["synced"] = today
    out["status"] = status
    if name:
        out["name"] = name
        out["aliases"] = [name]
    desc = frontmatter.get("description")
    if desc:
        out["description"] = desc
    out["date-created"] = frontmatter.get("date-created", today)
    out["cssclasses"] = ["claude-memory"]

    lv = frontmatter.get("last-validated")
    if lv:
        out["last-validated"] = lv
    sb = frontmatter.get("superseded-by")
    if sb:
        out["superseded-by"] = f"[[{sb}]]"
    qr = frontmatter.get("questioned-reason")
    if qr:
        out["questioned-reason"] = qr
    rc = frontmatter.get("referenced-count")
    if rc is not None:
        out["referenced-count"] = rc
    lr = frontmatter.get("last-referenced")
    if lr:
        out["last-referenced"] = lr
    ctx = frontmatter.get("contexts")
    if ctx:
        out["contexts"] = ctx

    return out


# ---------------------------------------------------------------------------
# T012: Wikilink injection
# ---------------------------------------------------------------------------

def _collect_vault_titles(vault_path: Path, scan_dirs: list[str]) -> list[str]:
    titles: list[str] = []
    for rel in scan_dirs:
        full = vault_path / rel
        if not full.is_dir():
            continue
        for md in full.glob("*.md"):
            titles.append(md.stem)
    return titles


def inject_wikilinks(body: str, vault_titles: list[str]) -> str:
    if not vault_titles:
        return body

    matched: list[str] = []
    for title in vault_titles:
        if title in body:
            body = body.replace(title, f"[[{title}]]", 1)
            matched.append(title)

    if matched:
        body = body.rstrip("\n") + "\n\n## Related\n\n"
        for m in matched:
            body += f"- [[{m}]]\n"

    return body


# ---------------------------------------------------------------------------
# T013: Sync a single file
# ---------------------------------------------------------------------------

def sync_file(
    source_path: Path,
    output_base: Path,
    project_name: str,
    vault_titles: list[str],
    subdir: Path | None = None,
) -> bool:
    result = parse_memory_file(source_path)
    if result is None:
        logger.warning("Skipping %s: could not parse", source_path)
        return False

    frontmatter, body = result

    # Check for broken superseded-by references
    file_status = frontmatter.get("status", "")
    if file_status == "revised":
        ref = frontmatter.get("superseded-by", "")
        if ref and not (source_path.parent / ref).exists():
            logger.warning("Broken superseded-by reference in %s: %s not found", source_path.name, ref)

    transformed = transform_frontmatter(frontmatter, project_name)
    processed_body = inject_wikilinks(body, vault_titles)

    output_dir = output_base / project_name
    # Mirror topic subfolders (memory/<topic>/x.md -> <project>/<topic>/x.md)
    for part in (subdir.parts if subdir else ()):
        clean = sanitize_filename(part)
        if clean and clean not in (".", ".."):
            output_dir = output_dir / clean
    output_dir.mkdir(parents=True, exist_ok=True)
    output_name = sanitize_filename(source_path.name)
    output_file = output_dir / output_name

    fm_text = yaml.dump(transformed, default_flow_style=False, sort_keys=False, allow_unicode=True)
    output_file.write_text(f"---\n{fm_text}---\n{processed_body}", encoding="utf-8")
    return True


# ---------------------------------------------------------------------------
# T014: Main orchestrator with phase isolation
# ---------------------------------------------------------------------------

def main() -> int:
    if "--output-dir" in sys.argv[1:]:
        print(OUTPUT_DIR)
        return 0
    if os.environ.get("CLAUDE_CODE_SAFE_MODE") == "1" or os.environ.get("CLAUDE_CODE_SIMPLE") == "1":
        return 0

    setup_logging()

    if not OBSIDIAN_VAULT.is_dir():
        logger.error("Obsidian vault not found at %s", OBSIDIAN_VAULT)
        print(f"ERROR: Obsidian vault not found at {OBSIDIAN_VAULT}\n"
              "Create this folder, or set OBSIDIAN_VAULT to a folder of your own.", file=sys.stderr)
        return 1
    logger.info("Sync started")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    lock = SyncLock(LOCK_DIR_PATH)
    if not lock.acquire():
        logger.info("Could not acquire lock, skipping")
        return 0

    phase_results: dict[str, str] = {}

    try:
        # Phase 1: Activation tracking
        try:
            result = track_activation(CC_MEMORY_DIR, LAST_SYNC_FILE)
            if result:
                logger.info("Activation: %s", result)
            phase_results["activation"] = "ok"
        except Exception as exc:
            logger.error("Phase activation failed: %s", exc)
            phase_results["activation"] = f"FAILED: {exc}"

        # Phase 2: Context tagging
        try:
            result = tag_memory_contexts(CC_MEMORY_DIR)
            if result:
                logger.info("Context: %s", result)
            phase_results["context"] = "ok"
        except Exception as exc:
            logger.error("Phase context tagging failed: %s", exc)
            phase_results["context"] = f"FAILED: {exc}"

        # Phase 3: Staleness detection
        try:
            age_count = check_staleness(CC_MEMORY_DIR)
            phase_results["staleness"] = "ok"
        except Exception as exc:
            logger.error("Phase staleness failed: %s", exc)
            phase_results["staleness"] = f"FAILED: {exc}"
            age_count = 0

        # Phase 4: Project activity
        try:
            inactive_count = check_project_activity(CC_MEMORY_DIR)
            phase_results["project-activity"] = "ok"
        except Exception as exc:
            logger.error("Phase project-activity failed: %s", exc)
            phase_results["project-activity"] = f"FAILED: {exc}"
            inactive_count = 0

        total_flagged = age_count + inactive_count
        if total_flagged > 0:
            logger.info("Staleness: %d flagged (%d age, %d project-inactive)", total_flagged, age_count, inactive_count)
            print(f"{total_flagged} memories flagged as questioned ({age_count} age, {inactive_count} project-inactive)")

        # Phase 5: Find & sync changed files
        try:
            if "--force" in sys.argv[1:] or os.environ.get("MEMORY_SYNC_FORCE") == "1":
                LAST_SYNC_FILE.unlink(missing_ok=True)
            changed = find_changed_files(CC_MEMORY_DIR, LAST_SYNC_FILE)
            if not changed:
                logger.info("No changed files, housekeeping only")
            else:
                vault_titles = _collect_vault_titles(OBSIDIAN_VAULT, WIKILINK_DIRS)
                synced = 0
                for f in changed:
                    proj_dir, subdir = split_memory_path(f, CC_MEMORY_DIR)
                    proj_name = extract_project_name(proj_dir)
                    if sync_file(f, OUTPUT_DIR, proj_name, vault_titles, subdir=subdir):
                        synced += 1
                logger.info("Synced %d files", synced)
                LAST_SYNC_FILE.touch()
            phase_results["sync"] = "ok"
        except Exception as exc:
            logger.error("Phase sync failed: %s", exc)
            phase_results["sync"] = f"FAILED: {exc}"

        # Phase 6: Vault index, also when no memory changed: concepts, insights,
        # and copies deleted by hand change the vault without a copy
        try:
            generate_moc(OUTPUT_DIR)
            phase_results["index"] = "ok"
        except Exception as exc:
            logger.error("Phase index failed: %s", exc)
            phase_results["index"] = f"FAILED: {exc}"

        # Phase 7: Distillation check
        try:
            check_distillation_needed(CC_MEMORY_DIR)
            phase_results["distillation"] = "ok"
        except Exception as exc:
            logger.error("Phase distillation failed: %s", exc)
            phase_results["distillation"] = f"FAILED: {exc}"

        # Phase 8: Knowledge index refresh
        try:
            refresh_all_knowledge_indexes(CC_MEMORY_DIR, OUTPUT_DIR)
            phase_results["knowledge"] = "ok"
        except Exception as exc:
            logger.error("Phase knowledge failed: %s", exc)
            phase_results["knowledge"] = f"FAILED: {exc}"

        failed = [k for k, v in phase_results.items() if v.startswith("FAILED")]
        if failed:
            logger.info("Sync complete with errors in: %s", ", ".join(failed))
        else:
            logger.info("Sync complete: all phases ok")

    finally:
        lock.release()

    return 0


# ---------------------------------------------------------------------------
# T017: Detect active projects
# ---------------------------------------------------------------------------

STALENESS_VALIDATION_DAYS = int(os.environ.get("STALENESS_VALIDATION_DAYS", "90"))
STALENESS_INACTIVE_NO_REFS_DAYS = int(os.environ.get("STALENESS_INACTIVE_NO_REFS_DAYS", "60"))
STALENESS_ACTIVE_PROTECTION_DAYS = int(os.environ.get("STALENESS_ACTIVE_PROTECTION_DAYS", "30"))
PROJECT_INACTIVITY_DAYS = int(os.environ.get("PROJECT_INACTIVITY_DAYS", "60"))


def _iter_memory_dirs(cc_memory_dir: Path):
    if not cc_memory_dir.is_dir():
        return
    for mem_dir in cc_memory_dir.glob("*/memory"):
        if mem_dir.is_dir():
            yield mem_dir


def _is_hidden_below(path: Path, root: Path) -> bool:
    return any(part.startswith(".") for part in path.relative_to(root).parent.parts)


def _iter_memory_files(mem_dir: Path):
    """Yield memory files in mem_dir, including topic subfolders.

    Skips MEMORY.md index files at any level and files in hidden folders.
    """
    for md in sorted(mem_dir.rglob("*.md")):
        if md.name == "MEMORY.md" or _is_hidden_below(md, mem_dir):
            continue
        yield md


def detect_active_projects(cc_memory_dir: Path, last_sync_file: Path) -> list[Path]:
    last_sync_ts = last_sync_file.stat().st_mtime if last_sync_file.exists() else 0
    active: list[Path] = []
    for mem_dir in _iter_memory_dirs(cc_memory_dir):
        for md in _iter_memory_files(mem_dir):
            if md.stat().st_mtime > last_sync_ts:
                active.append(mem_dir)
                break
    return active


# ---------------------------------------------------------------------------
# T019: Update activation fields
# ---------------------------------------------------------------------------

def update_activation_fields(file_path: Path) -> None:
    result = parse_memory_file(file_path)
    if result is None:
        return
    fm, body = result
    fm["referenced-count"] = fm.get("referenced-count", 0) + 1
    fm["last-referenced"] = date.today().isoformat()
    write_memory_file(file_path, fm, body)


# ---------------------------------------------------------------------------
# T018: Track activation
# ---------------------------------------------------------------------------

def track_activation(cc_memory_dir: Path, last_sync_file: Path) -> str:
    active_dirs = detect_active_projects(cc_memory_dir, last_sync_file)
    if not active_dirs:
        return ""
    tracked = 0
    for mem_dir in active_dirs:
        for md in _iter_memory_files(mem_dir):
            result = parse_memory_file(md)
            if result is None:
                continue
            fm, _ = result
            if fm.get("status") == "questioned":
                continue
            update_activation_fields(md)
            tracked += 1
    if tracked > 0:
        return f"{tracked} memories activation-tracked"
    return ""


# ---------------------------------------------------------------------------
# T021: Flag memory as questioned
# ---------------------------------------------------------------------------

def flag_memory_questioned(file_path: Path, reason: str) -> bool:
    result = parse_memory_file(file_path)
    if result is None:
        return False
    fm, body = result
    current = fm.get("status", "active")
    if not is_valid_transition(current, "questioned"):
        return False
    fm["status"] = "questioned"
    fm["questioned-reason"] = reason
    write_memory_file(file_path, fm, body)
    return True


# ---------------------------------------------------------------------------
# T020: Check staleness
# ---------------------------------------------------------------------------

def check_staleness(cc_memory_dir: Path) -> int:
    today = date.today()
    threshold = today - timedelta(days=STALENESS_VALIDATION_DAYS)
    inactive_threshold = today - timedelta(days=STALENESS_INACTIVE_NO_REFS_DAYS)
    active_threshold = today - timedelta(days=STALENESS_ACTIVE_PROTECTION_DAYS)

    age_flagged = 0
    for mem_dir in _iter_memory_dirs(cc_memory_dir):
        for md in _iter_memory_files(mem_dir):
            result = parse_memory_file(md)
            if result is None:
                continue
            fm, _ = result
            status = fm.get("status", "active")
            if status in ("retired", "revised"):
                continue

            last_ref = fm.get("last-referenced", "")
            if last_ref:
                try:
                    lr_date = date.fromisoformat(str(last_ref))
                    if lr_date >= active_threshold:
                        continue
                except ValueError:
                    pass

            validated = fm.get("last-validated", "")
            ref_count = fm.get("referenced-count")
            should_flag = False
            flag_reason = "age"

            if ref_count is not None or last_ref:
                try:
                    rc = int(ref_count or 0)
                except (ValueError, TypeError):
                    rc = 0
                if rc == 0:
                    flag_reason = "inactive"
                    if not validated:
                        should_flag = True
                    else:
                        try:
                            if date.fromisoformat(str(validated)) < inactive_threshold:
                                should_flag = True
                        except ValueError:
                            should_flag = True
                else:
                    if not validated:
                        should_flag = True
                    else:
                        try:
                            if date.fromisoformat(str(validated)) < threshold:
                                should_flag = True
                        except ValueError:
                            should_flag = True
            else:
                if not validated:
                    should_flag = True
                else:
                    try:
                        if date.fromisoformat(str(validated)) < threshold:
                            should_flag = True
                    except ValueError:
                        should_flag = True

            if should_flag:
                if flag_memory_questioned(md, flag_reason):
                    age_flagged += 1

    return age_flagged


# ---------------------------------------------------------------------------
# T022: Check project activity
# ---------------------------------------------------------------------------

def check_project_activity(cc_memory_dir: Path) -> int:
    now = time.time()
    threshold = PROJECT_INACTIVITY_DAYS * 86400
    inactive_flagged = 0

    for mem_dir in _iter_memory_dirs(cc_memory_dir):
        newest_mtime = 0.0
        for md in _iter_memory_files(mem_dir):
            mt = md.stat().st_mtime
            if mt > newest_mtime:
                newest_mtime = mt

        if newest_mtime == 0:
            continue

        age = now - newest_mtime
        if age > threshold:
            for md in _iter_memory_files(mem_dir):
                result = parse_memory_file(md)
                if result is None:
                    continue
                fm, _ = result
                status = fm.get("status", "active")
                if status in ("retired", "revised", "questioned"):
                    continue
                if flag_memory_questioned(md, "project-inactive"):
                    inactive_flagged += 1

    return inactive_flagged


# ---------------------------------------------------------------------------
# T024: MOC generation
# ---------------------------------------------------------------------------

DISTILLATION_THRESHOLD = 20


def generate_moc(output_dir: Path) -> None:
    moc_file = output_dir / "MOC-Claude-Memory.md"
    today = date.today().isoformat()

    projects = sorted(
        d.name for d in output_dir.iterdir()
        if d.is_dir() and not d.name.startswith(".")
    )

    lines: list[str] = []
    lines.append("---")
    lines.append("tags:")
    lines.append("  - MOC")
    lines.append("  - claude-memory")
    lines.append(f"synced: {today}")
    lines.append("---")
    lines.append("")
    lines.append("# Claude Memory Index")
    lines.append("")
    lines.append("Map of Content for all synced Claude Code memories.")
    lines.append("")

    if not projects:
        lines.append("No project memories synced yet.")
    else:
        for project in projects:
            if project == "insights":
                continue
            lines.append(f"## {project}")
            lines.append("")

            proj_dir = output_dir / project
            # Top-level notes first, then notes in topic subfolders
            notes = sorted(
                (n for n in proj_dir.rglob("*.md") if not _is_hidden_below(n, proj_dir)),
                key=lambda n: (n.parent != proj_dir, n.relative_to(proj_dir).as_posix()),
            )
            for note_file in notes:
                result = parse_memory_file(note_file)
                if result is None:
                    lines.append(f"- [[{note_file.stem}]]")
                    continue
                fm, _ = result
                note_name = note_file.stem
                mem_type = fm.get("memory-type", "")
                description = fm.get("description", "")
                note_status = fm.get("status", "")
                q_reason = fm.get("questioned-reason", "")

                badge = f"`[{mem_type}]` " if mem_type and mem_type != "unknown" else ""
                status_tag = ""
                if note_status == "questioned":
                    status_tag = f" `[questioned: {q_reason}]`" if q_reason else " `[questioned]`"
                elif note_status in ("retired", "revised"):
                    status_tag = f" `[{note_status}]`"

                if description:
                    lines.append(f"- {badge}[[{note_name}]] - {description}{status_tag}")
                else:
                    lines.append(f"- {badge}[[{note_name}]]{status_tag}")

            lines.append("")

    # Concepts section
    concepts_dir = output_dir / "concepts"
    if concepts_dir.is_dir():
        entries: list[str] = []
        for cf in sorted(concepts_dir.glob("*.md")):
            result = parse_memory_file(cf)
            if result is None:
                continue
            fm, _ = result
            c_status = fm.get("status", "")
            if c_status in ("retired", "merged"):
                continue
            c_name = cf.stem
            c_desc = fm.get("description", "")
            sc = fm.get("source-count", "")
            mc = fm.get("membership-count", "")
            c_badge = f"`[{sc} sources, {mc} members]` " if sc and mc else ""
            c_stag = " `[questioned]`" if c_status == "questioned" else ""
            if c_desc:
                entries.append(f"- {c_badge}[[{c_name}]] - {c_desc}{c_stag}")
            else:
                entries.append(f"- {c_badge}[[{c_name}]]{c_stag}")
        if entries:
            lines.append("## Concepts")
            lines.append("")
            lines.extend(entries)
            lines.append("")

    # Insights section
    insights_dir = output_dir / "insights"
    if insights_dir.is_dir():
        entries = []
        for inf in sorted(insights_dir.glob("*.md")):
            result = parse_memory_file(inf)
            if result is None:
                continue
            fm, _ = result
            i_status = fm.get("status", "")
            if i_status in ("retired", "revised"):
                continue
            i_name = inf.stem
            i_desc = fm.get("description", "")
            sp = fm.get("source-projects", [])
            sp_str = ", ".join(sp) if isinstance(sp, list) else str(sp) if sp else ""
            if i_desc and sp_str:
                entries.append(f"- [[{i_name}]] - {i_desc} (projects: {sp_str})")
            elif i_desc:
                entries.append(f"- [[{i_name}]] - {i_desc}")
            else:
                entries.append(f"- [[{i_name}]]")
        if entries:
            lines.append("## Insights")
            lines.append("")
            lines.extend(entries)
            lines.append("")

    content = "\n".join(lines) + "\n"
    if moc_file.exists():
        # A new date alone is no reason to touch the vault
        existing = moc_file.read_text(encoding="utf-8", errors="replace")
        if _without_sync_date(existing) == _without_sync_date(content):
            return
    moc_file.write_text(content, encoding="utf-8")


def _without_sync_date(text: str) -> str:
    return re.sub(r"^synced: .*$", "", text, count=1, flags=re.MULTILINE)


# ---------------------------------------------------------------------------
# T025: Parse concept membership
# ---------------------------------------------------------------------------

def parse_concept_membership(concept_file: Path) -> list[str]:
    text = concept_file.read_text(encoding="utf-8")
    projects: set[str] = set()
    in_membership = False
    for line in text.splitlines():
        if line == "## Membership":
            in_membership = True
            continue
        if in_membership and line.startswith("## ") and not line.startswith("### "):
            break
        if in_membership:
            m = re.search(r"`([^/]+)/", line)
            if m:
                projects.add(m.group(1))
    return sorted(projects)


# ---------------------------------------------------------------------------
# T026: Parse insight projects
# ---------------------------------------------------------------------------

def parse_insight_projects(insight_file: Path) -> list[str]:
    result = parse_memory_file(insight_file)
    if result is None:
        return []
    fm, _ = result
    sp = fm.get("source-projects", [])
    if isinstance(sp, list):
        return [str(p).strip() for p in sp if str(p).strip()]
    return []


# ---------------------------------------------------------------------------
# T027: Build knowledge entries
# ---------------------------------------------------------------------------

def _format_context_hint(file_path: Path, max_tags: int = 5) -> str:
    result = parse_memory_file(file_path)
    if result is None:
        return ""
    fm, _ = result
    ctx = fm.get("contexts", [])
    if not ctx or not isinstance(ctx, list):
        return ""
    tags = sorted(str(t) for t in ctx)[:max_tags]
    return f" (when: {', '.join(tags)})"


def build_knowledge_entries(output_dir: Path) -> dict[str, str]:
    concepts_dir = output_dir / "concepts"
    insights_dir = output_dir / "insights"
    knowledge_map: dict[str, str] = {}

    if concepts_dir.is_dir():
        for cfile in concepts_dir.glob("*.md"):
            result = parse_memory_file(cfile)
            if result is None:
                continue
            fm, _ = result
            c_status = fm.get("status", "")
            if c_status in ("retired", "merged", "questioned"):
                continue
            c_name = fm.get("name", "")
            c_desc = fm.get("description", "")
            if not c_name:
                continue
            ctx_hint = _format_context_hint(cfile)
            triggers = fm.get("triggers", "")
            trigger_suffix = f" | Trigger: {triggers}" if triggers else ""
            entry = f"- [{c_name}]({cfile}) — {c_desc}{ctx_hint}{trigger_suffix}\n"
            for proj in parse_concept_membership(cfile):
                knowledge_map.setdefault(proj, "")
                knowledge_map[proj] += entry

        # Hierarchy-aware: generalizes propagation
        for cfile in concepts_dir.glob("*.md"):
            result = parse_memory_file(cfile)
            if result is None:
                continue
            fm, _ = result
            c_name = fm.get("name", "")
            if not c_name:
                continue
            generalizes = fm.get("generalizes", [])
            if not isinstance(generalizes, list):
                continue
            for child_name in generalizes:
                child_file = concepts_dir / f"{child_name}.md"
                if not child_file.is_file():
                    continue
                child_result = parse_memory_file(child_file)
                if child_result is None:
                    continue
                child_fm, _ = child_result
                child_desc = child_fm.get("description", "")
                child_hint = _format_context_hint(child_file)
                child_triggers = child_fm.get("triggers", "")
                child_trigger_suffix = f" | Trigger: {child_triggers}" if child_triggers else ""
                child_entry = f"- [{child_name}]({child_file}) — {child_desc}{child_hint}{child_trigger_suffix}\n"
                for proj, entries in knowledge_map.items():
                    if f"[{c_name}]" in entries and f"[{child_name}]" not in entries:
                        knowledge_map[proj] += child_entry

    if insights_dir.is_dir():
        for ifile in insights_dir.glob("*.md"):
            result = parse_memory_file(ifile)
            if result is None:
                continue
            fm, _ = result
            i_name = fm.get("name", "")
            i_desc = fm.get("description", "")
            if not i_name:
                continue
            ctx_hint = _format_context_hint(ifile)
            entry = f"- [{i_name}]({ifile}) — {i_desc}{ctx_hint}\n"
            for proj in parse_insight_projects(ifile):
                knowledge_map.setdefault(proj, "")
                knowledge_map[proj] += entry

    return knowledge_map


# ---------------------------------------------------------------------------
# T028: Write knowledge section
# ---------------------------------------------------------------------------

def write_knowledge_section(memory_md: Path, entries: str) -> None:
    new_section = f"## Knowledge\n\n{entries}"

    if not memory_md.exists():
        memory_md.parent.mkdir(parents=True, exist_ok=True)
        memory_md.write_text(f"{new_section}\n", encoding="utf-8")
        return

    text = memory_md.read_text(encoding="utf-8")
    if "## Knowledge" in text:
        existing = text[text.index("## Knowledge"):]
        if existing.rstrip() == new_section.rstrip():
            return
        text = text[:text.index("## Knowledge")]

    text = text.rstrip("\n") + "\n"
    text += f"\n{new_section}\n"
    memory_md.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# T029: Refresh all knowledge indexes
# ---------------------------------------------------------------------------

def _fold_project_case(knowledge_map: dict[str, str]) -> dict[str, str]:
    """Key knowledge entries by case-folded project name.

    Concept members keep the vault folder names of earlier syncs ("openshell",
    "Blog"), while a project now resolves to its real directory name
    ("OpenShell", "blog"). Spellings that differ only in case are one project;
    their entries are merged, each line once.
    """
    folded: dict[str, list[str]] = {}
    for proj, entries in knowledge_map.items():
        lines = folded.setdefault(proj.casefold(), [])
        for line in entries.splitlines(keepends=True):
            if line not in lines:
                lines.append(line)
    return {proj: "".join(lines) for proj, lines in folded.items()}


def refresh_all_knowledge_indexes(cc_memory_dir: Path, vault_dir: Path) -> None:
    knowledge_map = _fold_project_case(build_knowledge_entries(vault_dir))
    if not knowledge_map:
        return
    for mem_dir in _iter_memory_dirs(cc_memory_dir):
        proj_dir_name = mem_dir.parent.name
        short_name = extract_project_name(proj_dir_name).casefold()
        if short_name in knowledge_map:
            memory_md = mem_dir / "MEMORY.md"
            write_knowledge_section(memory_md, knowledge_map[short_name])


# ---------------------------------------------------------------------------
# T030: Distillation check
# ---------------------------------------------------------------------------

def check_distillation_needed(cc_memory_dir: Path) -> None:
    last_distill = OUTPUT_DIR / ".last-distill"
    threshold = DISTILLATION_THRESHOLD

    count = 0
    if not last_distill.exists():
        for mem_dir in _iter_memory_dirs(cc_memory_dir):
            count += sum(1 for _ in _iter_memory_files(mem_dir))
    else:
        distill_ts = last_distill.stat().st_mtime
        for mem_dir in _iter_memory_dirs(cc_memory_dir):
            for md in _iter_memory_files(mem_dir):
                if md.stat().st_mtime > distill_ts:
                    count += 1

    if count >= threshold:
        _write_distill_suggestion(count, last_distill)


def _write_distill_suggestion(count: int, last_distill: Path) -> None:
    global_memory = Path.home() / ".claude" / "MEMORY.md"
    if last_distill.exists():
        last_date = datetime.fromtimestamp(last_distill.stat().st_mtime).strftime("%Y-%m-%d")
        suggestion = f"- [Distillation suggested](memory-distill-suggestion.md) — {count} new memories since last run ({last_date})"
    else:
        suggestion = f"- [Distillation suggested](memory-distill-suggestion.md) — {count} memories, never distilled"

    if not global_memory.exists():
        global_memory.write_text(suggestion + "\n", encoding="utf-8")
        return

    text = global_memory.read_text(encoding="utf-8")
    if "Distillation suggested" in text:
        lines = text.splitlines()
        lines = [suggestion if "Distillation suggested" in l else l for l in lines]
        global_memory.write_text("\n".join(lines) + "\n", encoding="utf-8")
    else:
        with global_memory.open("a", encoding="utf-8") as f:
            f.write(suggestion + "\n")


# ---------------------------------------------------------------------------
# T032: Read contexts config
# ---------------------------------------------------------------------------

DEFAULT_VOCABULARY = [
    "writing", "debugging", "reviewing", "implementing",
    "configuring", "planning", "researching", "refactoring",
]

DEFAULT_SKILL_MAPPING = {
    "blog:": "writing",
    "copyedit:": "reviewing",
    "prose:": "writing",
    "code-review": "reviewing",
    "simplify": "refactoring",
    "systematic-debugging": "debugging",
    "speckit-spex": "planning",
    "speckit-implement": "implementing",
    "speckit-plan": "planning",
    "rosa:": "configuring",
    "deep-research": "researching",
}

CONTEXTS_MAX_TAGS_MEMORY = int(os.environ.get("CONTEXTS_MAX_TAGS_PER_MEMORY", "8"))
CONTEXTS_MAX_TAGS_ENTRY = int(os.environ.get("CONTEXTS_MAX_TAGS_PER_ENTRY", "5"))


def read_contexts_config() -> dict:
    config_paths = list(Path.home().glob(
        ".claude/plugins/cache/memory-plugin-development/memory/*/knowledge/config.yaml"
    ))
    config_file = sorted(config_paths)[-1] if config_paths else None

    result = {
        "vocabulary": list(DEFAULT_VOCABULARY),
        "skill_mapping": dict(DEFAULT_SKILL_MAPPING),
        "max_tags_per_memory": CONTEXTS_MAX_TAGS_MEMORY,
        "max_tags_per_entry": CONTEXTS_MAX_TAGS_ENTRY,
    }

    if config_file is None or not config_file.is_file():
        return result

    try:
        data = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    except Exception:
        logger.warning("Failed to parse contexts config: %s", config_file)
        return result

    if not isinstance(data, dict):
        return result

    ctx = data.get("contexts", {})
    if not isinstance(ctx, dict):
        return result

    vocab = ctx.get("vocabulary")
    if isinstance(vocab, list) and vocab:
        result["vocabulary"] = [str(v) for v in vocab]

    sm = ctx.get("skill_mapping")
    if isinstance(sm, dict) and sm:
        result["skill_mapping"] = {str(k): str(v) for k, v in sm.items()}

    if "CONTEXTS_MAX_TAGS_PER_MEMORY" not in os.environ:
        val = ctx.get("max_tags_per_memory")
        if isinstance(val, int):
            result["max_tags_per_memory"] = val

    if "CONTEXTS_MAX_TAGS_PER_ENTRY" not in os.environ:
        val = ctx.get("max_tags_per_entry")
        if isinstance(val, int):
            result["max_tags_per_entry"] = val

    return result


# ---------------------------------------------------------------------------
# T033: Detect activity type
# ---------------------------------------------------------------------------

def detect_activity_type(config: dict) -> str:
    skill_mapping = config.get("skill_mapping", {})
    invoked_skills: list[str] = []

    env_skills = os.environ.get("CLAUDE_SKILL_INVOCATIONS", "")
    if env_skills:
        invoked_skills = [s.strip() for s in env_skills.split(",") if s.strip()]

    if not invoked_skills:
        transcript_dir = Path.home() / ".local" / "share" / "cc-deck" / "transcripts"
        if transcript_dir.is_dir():
            recent = None
            if LAST_SYNC_FILE.exists():
                sync_ts = LAST_SYNC_FILE.stat().st_mtime
                for tf in transcript_dir.glob("*.txt"):
                    if tf.stat().st_mtime > sync_ts:
                        if recent is None or tf.stat().st_mtime > recent.stat().st_mtime:
                            recent = tf
            else:
                cutoff = time.time() - 600
                for tf in transcript_dir.glob("*.txt"):
                    if tf.stat().st_mtime > cutoff:
                        if recent is None or tf.stat().st_mtime > recent.stat().st_mtime:
                            recent = tf

            if recent is not None:
                try:
                    text = recent.read_text(encoding="utf-8", errors="replace")
                    patterns = [p.rstrip(":") for p in skill_mapping]
                    for pattern in patterns:
                        if f"/{pattern}" in text or pattern in text:
                            invoked_skills.append(pattern)
                except OSError:
                    pass

    if not invoked_skills:
        return "general"

    matched: set[str] = set()
    for skill in invoked_skills:
        for pattern, activity in skill_mapping.items():
            if skill.startswith(pattern) or pattern in skill:
                matched.add(activity)
                break

    if matched:
        return sorted(matched)[0]
    return "general"


# ---------------------------------------------------------------------------
# T035: Update contexts field
# ---------------------------------------------------------------------------

def update_contexts_field(file_path: Path, new_tag: str, config: dict) -> bool:
    if not new_tag or not file_path.is_file():
        return False

    vocabulary = config.get("vocabulary", [])
    max_tags = config.get("max_tags_per_memory", 8)

    if vocabulary and new_tag not in vocabulary:
        logger.warning("Skipping invalid context tag '%s' (not in vocabulary)", new_tag)
        return False

    result = parse_memory_file(file_path)
    if result is None:
        return False

    fm, body = result
    contexts = fm.get("contexts", [])
    if not isinstance(contexts, list):
        contexts = []

    if new_tag in contexts:
        return False

    contexts.append(new_tag)
    while len(contexts) > max_tags:
        contexts.pop(0)

    fm["contexts"] = contexts
    write_memory_file(file_path, fm, body)
    return True


# ---------------------------------------------------------------------------
# T036: Tag memory contexts orchestrator
# ---------------------------------------------------------------------------

def tag_memory_contexts(cc_memory_dir: Path) -> str:
    config = read_contexts_config()
    activity_type = detect_activity_type(config)

    if not activity_type or activity_type == "general":
        return ""

    active_projects = detect_active_projects(cc_memory_dir, LAST_SYNC_FILE)
    if not active_projects:
        return ""

    tagged = 0
    for mem_dir in active_projects:
        for md in _iter_memory_files(mem_dir):
            result = parse_memory_file(md)
            if result is None:
                continue
            fm, _ = result
            if fm.get("status") == "questioned":
                continue
            if update_contexts_field(md, activity_type, config):
                tagged += 1

    if tagged > 0:
        return f"{tagged} memories context-tagged with '{activity_type}'"
    return ""


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sys.exit(main())
