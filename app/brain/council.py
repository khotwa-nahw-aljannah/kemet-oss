"""Ask several providers the same question and keep the answer most of them agree on.

The council is a decision function, not a network client: callers gather the
answers (the provider registry already knows how to fail over) and hand them
here. That keeps the agreement rules testable without a model call, and it
means a dead provider is just a missing candidate.

Two rules hold:

1. No answer is better than a made-up one. When nothing came back, the
   verdict carries no text and says why.
2. Agreement is measured on meaning-blind text: differences in spacing,
   diacritics, letter forms and case do not count as disagreement, because
   the same answer typed twice rarely comes back byte-identical.

Nothing here raises.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

DEFAULT_QUORUM = 2

_DIACRITICS = re.compile(r"[\u064B-\u0652\u0670\u0640]")
_WHITESPACE = re.compile(r"\s+")
_PUNCT = re.compile(r"[.,،؛;:!?؟\"'`()\[\]{}«»]+")


def normalise(text: str | None) -> str:
    """The comparison key: same answer, different typing."""
    body = str(text or "")
    body = _DIACRITICS.sub("", body)
    body = body.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    body = body.replace("ى", "ي").replace("ة", "ه")
    body = _PUNCT.sub(" ", body)
    body = _WHITESPACE.sub(" ", body).strip()
    return body.casefold()


@dataclass(frozen=True)
class Candidate:
    provider: str
    text: str | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return bool(str(self.text or "").strip()) and not self.error


@dataclass(frozen=True)
class Verdict:
    text: str | None
    agreement: int
    total: int
    method: str
    note: str = ""
    dissent: tuple[str, ...] = field(default_factory=tuple)

    @property
    def answered(self) -> bool:
        return self.text is not None


def _coerce(item: object) -> Candidate | None:
    if isinstance(item, Candidate):
        return item
    if isinstance(item, dict):
        return Candidate(
            provider=str(item.get("provider") or ""),
            text=item.get("text"),
            error=item.get("error"),
        )
    return None


def deliberate(
    candidates,
    *,
    quorum: int = DEFAULT_QUORUM,
    prefer: tuple[str, ...] = (),
) -> Verdict:
    """Pick the answer the most providers agree on.

    `prefer` breaks a tie between equally-agreed answers: the earliest
    provider in that order wins, so the same input always gives the same
    verdict.
    """
    rows = [row for row in (_coerce(item) for item in (candidates or ())) if row]
    answered = [row for row in rows if row.ok]
    total = len(answered)
    if not answered:
        return Verdict(
            text=None,
            agreement=0,
            total=0,
            method="none",
            note="no_answers" if rows else "no_candidates",
        )

    groups: dict[str, list[Candidate]] = {}
    for row in answered:
        groups.setdefault(normalise(row.text), []).append(row)

    order = {name: index for index, name in enumerate(prefer)}

    def rank(key: str) -> tuple[int, int, int]:
        members = groups[key]
        first = min(order.get(row.provider, len(order)) for row in members)
        return (-len(members), first, answered.index(members[0]))

    best = min(groups, key=rank)
    members = groups[best]
    winner = min(members, key=lambda row: (order.get(row.provider, len(order)), answered.index(row)))
    dissent = tuple(
        row.provider for row in answered if normalise(row.text) != best
    )
    agreement = len(members)
    method = "unanimous" if agreement == total else "majority"

    if agreement < max(1, int(quorum)) and total > 1:
        return Verdict(
            text=None,
            agreement=agreement,
            total=total,
            method="split",
            note="no_quorum",
            dissent=dissent,
        )

    return Verdict(
        text=str(winner.text).strip(),
        agreement=agreement,
        total=total,
        method=method,
        dissent=dissent,
    )


# --- when a second opinion is worth the extra calls -------------------------

COUNCIL_COMMAND = "/council"

_ASKED = (
    "رأي تاني", "راى تاني", "رأي ثاني", "اسأل المجلس", "اسال المجلس",
    "راجع مع حد", "متأكد", "متاكد", "أكيد؟", "اكيد؟",
)
_HIGH_STAKES = (
    "دوا", "دواء", "جرعة", "جرعه", "تشخيص", "اعراض", "أعراض", "طبيب", "دكتور",
    "فلوس", "سعر", "عقد", "محضر", "شكوى", "قانون", "غرامة", "بنك", "قرض",
    "فتوى", "حرام", "حلال", "طلاق", "ميراث",
)
_LONG_QUESTION = 400
_MULTI_PART_MARKS = 2


@dataclass(frozen=True)
class Need:
    needed: bool
    reason: str


def needs_council(text: str | None, *, explicit: bool = False) -> Need:
    """Whether this question deserves more than one provider's answer.

    The default is no: every extra provider spends a free daily quota the
    owner cannot top up, so the council runs on an explicit request or on a
    clear signal, never on every message.
    """
    body = str(text or "").strip()
    if not body:
        return Need(False, "empty")
    if explicit or body.casefold().startswith(COUNCIL_COMMAND):
        return Need(True, "explicit")
    folded = normalise(body)
    if any(normalise(marker) in folded for marker in _ASKED):
        return Need(True, "asked_for_it")
    if sum(body.count(mark) for mark in "؟?") >= _MULTI_PART_MARKS:
        return Need(True, "multi_part")
    if any(normalise(word) in folded for word in _HIGH_STAKES):
        return Need(True, "high_stakes")
    if len(body) >= _LONG_QUESTION:
        return Need(True, "long")
    return Need(False, "single_answer")
