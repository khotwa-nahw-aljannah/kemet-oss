"""Exact label/value lookups in extracted document text."""
from __future__ import annotations

import re

_REQUEST = re.compile(r"^(?:[اأ]كتب(?:لي)?|هات(?:لي)?|اقر[اأ]|اقر[أا]لي|قول(?:لي)?|ما(?: هو)?|ايه|إيه)\b")
_FIELD = re.compile(r"^[ \t]*([^\n:：]{3,70})\s*[:：]\s*([\w][\w./ -]{0,54})[ \t]*$", re.M)


def _tokens(value: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", value.casefold()))


def asks_for_image_text(question: str) -> bool:
    return bool(re.search(r"مكتوب|اقر[اأأإ]|استخرج|انسخ|\bالنص\b|\bرمز\b|code|transcrib", question, re.I))


def only_read_image_text(question: str) -> bool:
    return bool(re.fullmatch(
        r"(?:اقر[أا](?:لي| لي)?|انسخ(?:لي| لي)?|استخرج(?:لي| لي)?)\s+"
        r"(?:(?:النص|الكلام)(?:\s+(?:المكتوب|اللي))?\s+(?:في|من)\s+)?"
        r"(?:الصورة|الصوره|المرفق)[\s.؟!]*", question.strip(),
    ))


def answer(question: str, document_text: str) -> str | None:
    body = question.strip()
    if not _REQUEST.match(body) or not re.search(r"(?:المرفق|الملف|المستند|الصفحة|الوثيقة|الصورة|الصوره)\b", body):
        return None
    needle = f" {_tokens(body)} "
    found = set()
    for name, value in _FIELD.findall(document_text):
        label = _tokens(name)
        # Generic labels such as just "code" are not enough to identify a field.
        if len(label.split()) < 2 or f" {label} " not in needle:
            continue
        found.add(value.strip())
    return next(iter(found)) if len(found) == 1 else None
