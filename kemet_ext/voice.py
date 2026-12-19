"""Deterministic checks that a reply reads like a person, not a service desk.

From the Telegram build guide: two lines on Telegram, no openers, no customer
service sign-off, one question at most, no raw formatting characters, a typing
pause that grows with the reply, and long answers split into two messages.
Nothing here calls a model; these are rules a reply either passes or fails.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

OPENERS = ("بالتأكيد", "أكيد", "طبعا", "بالطبع", "حسنا", "حسناً", "تمام يا فندم",
           "سؤال رائع", "سؤال جميل", "شكرا لسؤالك")
CLOSERS = ("لو محتاج حاجة تانية", "لو محتاج أي حاجة تانية", "أنا موجود لو",
           "لا تتردد", "تحت أمرك", "أي حاجة تانية أنا موجود", "أتمنى أكون أفدتك")
MARKDOWN = ("**", "__", "`", "##", "~~")


@dataclass(frozen=True)
class Issue:
    code: str
    detail: str


def _lines(text: str) -> list[str]:
    return [ln.strip() for ln in (text or "").splitlines() if ln.strip()]


def _sentences(text: str) -> list[str]:
    parts = re.split(r"[.؟!\n]+", text or "")
    return [p.strip() for p in parts if p.strip()]


def issues(text: str, *, max_lines: int = 2, max_questions: int = 1) -> list[Issue]:
    found: list[Issue] = []
    body = (text or "").strip()
    if not body:
        return [Issue("empty", "الرد فاضي")]
    lines = _lines(body)
    if len(lines) > max_lines:
        found.append(Issue("too_long", f"{len(lines)} سطر والمفروض {max_lines}"))
    first = _sentences(body)[0] if _sentences(body) else ""
    for opener in OPENERS:
        if first.startswith(opener):
            found.append(Issue("opener", opener))
            break
    tail = body[-80:]
    for closer in CLOSERS:
        if closer in tail:
            found.append(Issue("closer", closer))
            break
    questions = body.count("؟") + body.count("?")
    if questions > max_questions:
        found.append(Issue("too_many_questions", str(questions)))
    for mark in MARKDOWN:
        if mark in body:
            found.append(Issue("raw_markdown", mark))
            break
    words = len(body.split())
    if len(_lines(body)) == 1 and words > 60:
        found.append(Issue("wall_of_text", str(words)))
    return found


def passes(text: str, **kw) -> bool:
    return not issues(text, **kw)


def typing_delay(text: str) -> float:
    """A pause in seconds: grows with the reply, never instant, never long."""
    words = len((text or "").split())
    return round(min(4.0, max(0.8, words * 0.12)), 2)


def split_message(text: str, *, limit: int = 2) -> list[str]:
    """Long answers go out as two messages with a pause, not one block."""
    lines = _lines(text)
    if len(lines) <= limit:
        return [text.strip()] if text.strip() else []
    mid = (len(lines) + 1) // 2
    return ["\n".join(lines[:mid]), "\n".join(lines[mid:])]
