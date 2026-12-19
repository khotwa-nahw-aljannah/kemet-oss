"""Institutions KEMET may name, and the ones it may not.

A refusal is honest. Pointing someone at a body that does not exist is not:
one measured answer told him to go and ask «دار الإفتاء للعلوم», which is
nobody. This module removes a sentence that names a body KEMET has not
verified, and hands back nothing to send when that leaves nothing worth
sending.

The list is data (app/institutions.json), so adding a real body is a one-line
change and never a code change.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

LIST_PATH = Path(__file__).with_name("institutions.json")

# The words that introduce a named body. A generic noun after them ("مكتبة
# جامعية") is advice, not a name, so it is left alone.
TRIGGERS = (
    "دار",
    "مكتبة",
    "جامعة",
    "معهد",
    "هيئة",
    "مركز",
    "أكاديمية",
    "اكاديمية",
    "وزارة",
    "كلية",
    "نقابة",
    "جمعية",
    "مؤسسة",
    "منظمة",
)

# Adjectives that make the phrase generic rather than a name.
GENERIC = frozenset(
    {
        "جامعية",
        "عامة",
        "كبيرة",
        "صغيرة",
        "علمية",
        "مركزية",
        "إلكترونية",
        "الكترونية",
        "رقمية",
        "محلية",
        "حكومية",
        "خاصة",
        "أهلية",
        "دولية",
        "متخصصة",
        "موثوقة",
        "معروفة",
        "جيدة",
        "جديدة",
        "قديمة",
        "وطنية",
    }
)

# A name is at most three words after the trigger.
NAME_WORDS = 3

_PUNCT = re.compile(r"[\u060c\u061b\u061f.,!?;:()\[\]\"'«»\u2013\u2014-]")
_SPACES = re.compile(r"\s+")

# Arabic that differs only in diacritics or letter shape must compare equal.
_FOLD = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"}
)
_DIACRITICS = re.compile(r"[\u064B-\u0652\u0670\u0640]")


def normalise(text: str) -> str:
    """Fold a phrase to the shape the comparison uses."""
    body = _DIACRITICS.sub("", text or "")
    body = body.translate(_FOLD)
    body = _PUNCT.sub(" ", body)
    return _SPACES.sub(" ", body).strip()


@lru_cache(maxsize=1)
def known() -> frozenset[str]:
    """The verified bodies, normalised."""
    try:
        data: Any = json.loads(LIST_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return frozenset()
    names = data.get("known") if isinstance(data, dict) else None
    if not isinstance(names, list):
        return frozenset()
    return frozenset(normalise(str(name)) for name in names if str(name).strip())


def _known_words() -> set[str]:
    """Every word that appears in a verified name.

    A sentence that only brushes against a verified body's words ("وزارة")
    is not naming a new body, so those words never trigger on their own.
    """
    words: set[str] = set()
    for name in known():
        words.update(name.split())
    return words


def _is_known(phrase: str) -> bool:
    body = normalise(phrase)
    if not body:
        return True
    for name in known():
        if body == name or body.startswith(name + " ") or name.startswith(body + " "):
            return True
    return False


@lru_cache(maxsize=1)
def _triggers() -> frozenset[str]:
    return frozenset(normalise(word) for word in TRIGGERS)


@lru_cache(maxsize=1)
def _generic() -> frozenset[str]:
    return frozenset(normalise(word) for word in GENERIC)


def find_unknown(text: str) -> list[str]:
    """The unverified body names in a piece of text, in order."""
    tokens = normalise(text).split()
    if not tokens:
        return []
    triggers = _triggers()
    generic = _generic()
    known_words = _known_words()
    found: list[str] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token not in triggers:
            index += 1
            continue
        words: list[str] = [token]
        cursor = index + 1
        while cursor < len(tokens) and len(words) <= NAME_WORDS:
            nxt = tokens[cursor]
            if nxt in triggers or nxt in generic:
                break
            words.append(nxt)
            cursor += 1
        phrase = " ".join(words)
        # A trigger on its own, or one that is only a verified body's own
        # words, is not a name.
        if len(words) == 1 or all(word in known_words for word in words):
            index += 1
            continue
        if _is_known(phrase):
            index = cursor
            continue
        found.append(phrase)
        index = cursor
    return found


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?\u061f\n])\s+", text or "")
    return [part for part in parts if part.strip()]


def scrub(text: str) -> str | None:
    """Remove every sentence that names an unverified body.

    Returns the remaining text, or None when nothing worth sending is left.
    A reply that only existed to point at an invented body is not a reply.
    """
    body = (text or "").strip()
    if not body:
        return body
    if not find_unknown(body):
        return body
    kept = [part for part in _sentences(body) if not find_unknown(part)]
    remaining = " ".join(kept).strip()
    if not remaining:
        return None
    # One short clause left after the cut is a fragment, not an answer.
    if len(remaining.split()) < 4:
        return None
    return remaining
