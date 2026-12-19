"""Replies that offer something nobody mentioned.

On WhatsApp KEMET once answered with «لو الأغنية دي عايز تسمعها قوللي
هبعتها لك» to a message that had no song in it. A sentence that offers a
file, a photo, a video, a song or a link that appears nowhere in the
conversation is not a reply to what was said, so it is dropped here.
"""

from __future__ import annotations

import re
from typing import Iterable, Sequence

# The thing offered, and the root that finds it in Arabic text.
ARTIFACT_ROOTS = {
    "أغنية": "أغن",
    "ملف": "ملف",
    "صورة": "صور",
    "فيديو": "فيديو",
    "مقطع": "مقطع",
    "رابط": "رابط",
    "لينك": "لينك",
}

_SENTENCE_SPLIT = re.compile(r"(?<=[.!؟?؛;\n])\s+")


def invented_artifacts(
    reply: str | None, sources: Iterable[str | None]
) -> list[str]:
    """Artifacts the reply offers that no source ever mentioned."""
    text = reply or ""
    source_text = " ".join(source or "" for source in sources)
    return [
        name
        for name, root in ARTIFACT_ROOTS.items()
        if root in text and root not in source_text
    ]


def strip_invented_artifacts(
    reply: str | None, sources: Sequence[str | None] | Iterable[str | None]
) -> tuple[str, list[str]]:
    """Drop every sentence that offers an artifact nobody mentioned."""
    text = (reply or "").strip()
    if not text:
        return "", []

    source_list = list(sources)
    source_text = " ".join(source or "" for source in source_list)
    kept: list[str] = []
    removed: list[str] = []

    for sentence in _SENTENCE_SPLIT.split(text):
        if not sentence.strip():
            continue
        offending = [
            name
            for name, root in ARTIFACT_ROOTS.items()
            if root in sentence and root not in source_text
        ]
        if offending:
            for name in offending:
                if name not in removed:
                    removed.append(name)
            continue
        kept.append(sentence.strip())

    return " ".join(kept).strip(), removed
