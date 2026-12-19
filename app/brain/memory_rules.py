"""Rules about what a remembered statement means, not where it is stored.

The store keeps every sentence he said. This decides which of them are still
true together: an explicit correction ("لأ، الصح ...") is him replacing what he
said before, so the older statement it corrects must not come back as context
and argue with him.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Mapping

# Said at the start of the message, these mean "what I said before was wrong".
# Only the forms that replace something. A message that opens with "لا "
# alone is usually worry or refusal ("لا تقلق، عايز أعرف مواعيد القطر"), and
# treating that as a correction would drop a real memory.
_CORRECTION_MARKERS = (
    "لأ",
    "لا،",
    "لا يا",
    "لا ",
    "الصح",
    "مش كده",
    "بالعكس",
    "غلط",
    "actually",
    "correction",
    "i meant",
)

_STOPWORDS = frozenset(
    {
        "في",
        "من",
        "على",
        "عن",
        "الى",
        "إلى",
        "ان",
        "أن",
        "إن",
        "هو",
        "هي",
        "انا",
        "أنا",
        "مع",
        "مش",
        "ده",
        "دي",
        "عايز",
        "عاوز",
    }
)

_WORD = re.compile(r"\w+", re.UNICODE)


def _tokens(text: str) -> set[str]:
    return {
        word
        for word in _WORD.findall((text or "").lower())
        if len(word) >= 3 and word not in _STOPWORDS
    }


def is_correction(text: str | None) -> bool:
    """True when the message opens by replacing something said before.

    A question is a question whatever it opens with: "لا تقلق، عايز أعرف
    مواعيد القطار؟" is worry, not a correction. That is where the false
    positive lives, so it is handled here rather than by dropping the plain
    markers - a missed correction leaves the corrected-away fact in context
    and the model repeats it about him.
    """
    body = (text or "").strip()
    if not body or body.endswith(("؟", "?")):
        return False
    head = body.lower()[:40]
    return any(head.startswith(marker) for marker in _CORRECTION_MARKERS)


_NEGATIONS = ("مش", "مب", "ما", "لا", "ماب", "غير")


def _negated(text: str) -> bool:
    """الجملة فيها نفي؟ (مش/مب/ما/لا/غير) ككلمة، مش جوّه كلمة."""
    words = set(_WORD.findall(str(text or "")))
    return any(neg in words for neg in _NEGATIONS)


def reconcile(memories: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """Drop the statements a later correction replaced.

    A statement counts as replaced when it shares at least two meaningful
    words with a correction that is newer than it. Everything else is kept:
    this removes a contradiction, not a conversation.

    A contradiction without an explicit correction is settled by one rule:
    when two statements share at least two meaningful words and exactly one of
    them is negated, the newer one wins and the older is dropped. Two positive
    statements that differ are both kept - they can be two different facts.

    The list has to arrive newest first. This function reads position as
    time: a correction only supersedes the statements below it, so a caller
    that hands over oldest-first gets the opposite answer. The order is the
    caller's contract, not something this function can check, and
    `tests/test_review_fixes.py` pins it.
    """
    items = list(memories)
    corrections = [
        (index, item)
        for index, item in enumerate(items)
        if is_correction(str(item.get("content") or ""))
    ]
    kept: list[Mapping[str, Any]] = []
    for index, item in enumerate(items):
        content = str(item.get("content") or "")
        if is_correction(content):
            kept.append(item)
            continue
        tokens = _tokens(content)
        superseded = False
        for correction_index, correction in corrections:
            if correction_index >= index:
                continue
            shared = tokens & _tokens(str(correction.get("content") or ""))
            if len(shared) >= 2:
                superseded = True
                break
        if not superseded and _negation_flip_superseded(
                tokens, _negated(content), items, index):
            superseded = True
        if not superseded:
            kept.append(item)
    return kept


def _negation_flip_superseded(tokens, negated, items, index) -> bool:
    """القاعدة الواحدة للتناقض: الأحدث بيكسب لو الفرق نفي.

    «بحب القهوة» وبعدها «مش بحب القهوة»: نفس الموضوع (كلمتين مشتركتين على
    الأقل) وواحد منهم منفي — الأحدث هو اللي بيكسب، والقديم بيتشال.
    ولو الاتنين إثبات وفيهم اختلاف، الاتنين بيفضلوا: ده ممكن يكونوا حاجتين
    مختلفين، وإحنا مش بنخمّن مين الصح. (قرار صاحب الحساب، ١٩ ديسمبر ٢٠٢٦.)
    """
    for newer_index in range(index):
        newer = items[newer_index]
        shared = tokens & _tokens(str(newer.get("content") or ""))
        if len(shared) < 2:
            continue
        if _negated(str(newer.get("content") or "")) != negated:
            return True
    return False


# A figure he gave the app a while ago is not today's figure. Prices, rates and
# fees move, so a subscription he mentioned in the spring cannot authorise the
# reply to state that number in December as if it were current. The memory
# itself stays: it is still something he said, and the ledger still weighs it
# as his words. What it stops being is a source for a figure stated now.
FIGURE_MEMORY_DAYS = 30


def _said_at(item: Mapping[str, Any]) -> datetime | None:
    stamp = item.get("created_at")
    if isinstance(stamp, datetime):
        return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)
    return None


def carries_current_figure(
    item: Mapping[str, Any], today: datetime | None = None
) -> bool:
    """Whether this memory may still stand behind a figure stated today.

    Only memories that carry a figure which decays with time are aged out: a
    name, a school, a preference is the same fact however old it is. A memory
    with no date cannot prove it is recent, so it does not carry a current
    figure either.
    """
    from app.brain import sourcing

    content = str(item.get("content") or "")
    if not sourcing.carries_decaying_figure(content):
        return True
    said = _said_at(item)
    if said is None:
        return False
    now = today or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now - said < timedelta(days=FIGURE_MEMORY_DAYS)


def current_figure_sources(
    memories: Iterable[Mapping[str, Any]], today: datetime | None = None
) -> list[str]:
    """The memory contents that may answer a figure asked today."""
    return [
        str(item.get("content") or "")
        for item in memories
        if carries_current_figure(item, today=today)
    ]


# What he said months ago is not today's figure, but it is still what he said.
# Silence answers a different question than the one he asked: "you told me in
# September it was 120" is true, useful, and carries its own date. The owner
# asked for this answer by name; until this shipped, the aged-out memory was
# simply dropped and the reply fell back to the honest stall.
ARABIC_MONTHS = (
    "يناير",
    "فبراير",
    "مارس",
    "أبريل",
    "مايو",
    "يونيو",
    "يوليو",
    "أغسطس",
    "سبتمبر",
    "أكتوبر",
    "نوفمبر",
    "ديسمبر",
)


def aged_figure_memories(
    memories: Iterable[Mapping[str, Any]], today: datetime | None = None
) -> list[Mapping[str, Any]]:
    """The memories that carry a figure and are too old to state as today's."""
    from app.brain import sourcing

    aged: list[Mapping[str, Any]] = []
    for item in memories:
        content = str(item.get("content") or "")
        if not content.strip():
            continue
        if not sourcing.carries_decaying_figure(content):
            continue
        if carries_current_figure(item, today=today):
            continue
        aged.append(item)
    return aged


def dated_restatement(
    memories: Iterable[Mapping[str, Any]],
    question: str | None,
    today: datetime | None = None,
) -> str | None:
    """One dated sentence for the figure he gave months ago, or None.

    Only when exactly one aged memory shares a word with the question. Two
    candidates are two different facts, and picking one is the same mistake as
    stating a stale number as today's. A memory with no date cannot say when he
    said it, so it cannot be restated with a month either.
    """
    asked = _tokens(question or "")
    matches = [
        item
        for item in aged_figure_memories(memories, today=today)
        if _tokens(str(item.get("content") or "")) & asked
    ]
    if len(matches) != 1:
        return None
    item = matches[0]
    said = _said_at(item)
    if said is None:
        return None
    content = str(item.get("content") or "").strip().rstrip(".")
    if not content:
        return None
    return f"قلتلي في {ARABIC_MONTHS[said.month - 1]} إن {content}"


def dated_fallback(
    reply: str | None,
    question: str | None,
    memories: Iterable[Mapping[str, Any]],
    today: datetime | None = None,
) -> str | None:
    """Replace the honest stall with the dated sentence it could have been.

    Only a stall is replaced. An answer that already says something is his
    answer, and this must never overwrite it.
    """
    from app.brain import grounding

    text = (reply or "").strip()
    if not text.startswith(grounding.HONEST_UNCERTAIN):
        return None
    return dated_restatement(memories, question, today=today)
