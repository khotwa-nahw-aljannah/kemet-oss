"""Sentences that claim something about him that nothing backs.

The report's second finding: he said he studies physics at 8pm, and the reply
came back adding "وكمان شغال على كيمياء وأحياء عشان تخلص الفصول اللي ورايا".
Nothing in the conversation said that.

The extraction guard already stops invented facts entering memory. This is
the reply-side guard: a sentence that is about him and carries two or more
content words no source contains is not a reply to what he said, so it is
dropped. One unknown word is allowed, because normal answers introduce
words ("راجع", "ابدأ") without inventing anything about him.
"""

from __future__ import annotations

import re
from typing import Iterable, Sequence

from app.brain.prompts import _tokens

# Sentences that talk about him rather than about the world.
ABOUT_HIM_MARKERS = (
    "انت", "أنت", "عندك", "بتذاكر", "بتدرس", "بتشتغل", "شغال على",
    "ساكن", "بتحب", "بتعمل", "خطتك", "مستواك",
)

# The shape of the actual embellishment: a true sentence about him with an
# extra clause bolted on by "وكمان". Only that shape is dropped, because a
# plain sentence about him is the normal answer and must survive.
ADDITIVE_MARKERS = ("وكمان", "و كمان", "كمان", "وأيضاً", "وأيضا", "وأنت كمان")

_SENTENCE_SPLIT = re.compile(r"(?<=[.!؟?؛;\n])\s+")


def _is_about_him(sentence: str) -> bool:
    return any(marker in sentence for marker in ABOUT_HIM_MARKERS)


def _is_additive(sentence: str) -> bool:
    return any(marker in sentence for marker in ADDITIVE_MARKERS)


def _head_before_additive(sentence: str) -> str:
    """The part of the sentence before the added clause, cleaned up."""
    cut = len(sentence)
    for marker in ADDITIVE_MARKERS:
        index = sentence.find(marker)
        if index != -1:
            cut = min(cut, index)
    return sentence[:cut].strip().rstrip("،, و").strip()


def unsupported_claims(
    reply: str | None, sources: Iterable[str | None]
) -> list[str]:
    """Content words in sentences about him that no source contains."""
    source_tokens: set[str] = set()
    for source in sources:
        source_tokens |= _tokens(source)

    unknown: list[str] = []
    for sentence in _SENTENCE_SPLIT.split(reply or ""):
        if not sentence.strip() or not _is_about_him(sentence):
            continue
        for token in _tokens(sentence):
            if token not in source_tokens and token not in unknown:
                unknown.append(token)
    return unknown


def strip_unsupported_claims(
    reply: str | None, sources: Sequence[str | None] | Iterable[str | None]
) -> tuple[str, list[str]]:
    """Drop the sentences about him that invent two or more things."""
    text = (reply or "").strip()
    if not text:
        return "", []

    source_list = list(sources)
    source_tokens: set[str] = set()
    for source in source_list:
        source_tokens |= _tokens(source)

    kept: list[str] = []
    removed: list[str] = []

    for sentence in _SENTENCE_SPLIT.split(text):
        if not sentence.strip():
            continue
        if _is_about_him(sentence):
            unknown = [
                token for token in _tokens(sentence) if token not in source_tokens
            ]
            if unknown and _is_additive(sentence):
                for token in unknown:
                    if token not in removed:
                        removed.append(token)
                # Keep what he did say, drop only the bolted-on clause.
                head = _head_before_additive(sentence)
                if head and _tokens(head):
                    kept.append(head)
                continue
        kept.append(sentence.strip())

    return " ".join(kept).strip(), removed
