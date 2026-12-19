"""A fingerprint of the source that is actually running.

/health reports it so a live request can prove which code is deployed. The
commit alone proves a deploy happened, not what the archive contained: a
stale archive was pushed twice and the commit looked healthy both times.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

_CACHE: str | None = None


def code_hash(root: Path | None = None) -> str:
    """Twelve hex characters over every Python file under `root`.

    Default root is this package, cached for the life of the process: the
    files cannot change under a running container. A root passed in is
    hashed fresh, which is what the tests use.
    """
    global _CACHE
    if root is None:
        if _CACHE is not None:
            return _CACHE
        root = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    value = digest.hexdigest()[:12]
    if root == Path(__file__).resolve().parent:
        _CACHE = value
    return value
