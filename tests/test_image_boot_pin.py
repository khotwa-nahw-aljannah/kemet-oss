"""The pin has to survive the image this tree says to build.

The tree ships a Dockerfile and a .dockerignore, and that pair is the
self-host path: CMD runs the migration runner before uvicorn. .dockerignore
drops tests/, so while the pin lived under tests/ the runner found no pin in
that image, printed STOP and exited before uvicorn ever started.

These tests build the tree the way that pair does, from its own ignore file
rather than a hand-made copy, and require the runner to pass there.
"""

from __future__ import annotations

import fnmatch
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "__pycache__", ".pytest_cache"}


def _ignore_patterns() -> list[str]:
    """The tree's own build-context ignore file, as patterns."""
    ignore = ROOT / ".dockerignore"
    if not ignore.exists():
        return []
    patterns = []
    for line in ignore.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append(line.rstrip("/"))
    return patterns


def _ignored(rel: str, patterns: list[str]) -> bool:
    """Whether the build context would leave this path out."""
    parts = rel.split("/")
    for pattern in patterns:
        if "/" in pattern:
            if rel == pattern or rel.startswith(pattern + "/"):
                return True
            if fnmatch.fnmatch(rel, pattern):
                return True
        elif any(fnmatch.fnmatch(part, pattern) for part in parts):
            return True
    return False


def _build_context(dest: Path) -> Path:
    patterns = _ignore_patterns()
    for path in ROOT.rglob("*"):
        rel = path.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        rel_posix = rel.as_posix()
        if _ignored(rel_posix, patterns):
            continue
        target = dest / rel
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif path.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    return dest


def _run_runner(context: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "scripts.apply_migrations", "--dry-run"],
        cwd=str(context),
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_the_pin_travels_with_the_image_the_tree_builds(tmp_path):
    context = _build_context(tmp_path / "context")

    # The shipped ignore file really does drop the test tree: that is the
    # whole reason the pin cannot live there.
    assert not (context / "tests").exists()
    assert (context / "migrations" / "digests.json").is_file()

    result = _run_runner(context)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "migrations in order" in result.stdout


def test_the_image_context_still_stops_on_a_tampered_pin(tmp_path):
    context = _build_context(tmp_path / "context")
    pin_path = context / "migrations" / "digests.json"
    assert pin_path.is_file()
    pinned = json.loads(pin_path.read_text(encoding="utf-8"))
    pinned[sorted(pinned)[0]] = "0" * 64
    pin_path.write_text(json.dumps(pinned), encoding="utf-8")

    result = _run_runner(context)

    assert result.returncode == 1, result.stdout + result.stderr
    assert "STOP" in result.stdout
