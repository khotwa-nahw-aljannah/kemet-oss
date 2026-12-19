"""استخراج حقائق من كلام صاحب الحساب (أول شخص) — بدون موديل."""

from __future__ import annotations

import re

PATTERNS = (
    (re.compile(r"(?:^|\s)(?:أنا|انا)\s+(?:بحب|احب|أحب)\s+([^.!؟\n]{3,60})"), "بحب"),
    (re.compile(r"(?:^|\s)اسمي\s+([^.!؟\n]{2,40})"), "اسمه"),
    (re.compile(r"(?:^|\s)(?:أنا|انا)\s+ساكن\s+(?:في|ف)\s+([^.!؟\n]{2,40})"), "ساكن في"),
    (re.compile(r"(?:^|\s)(?:أنا|انا)\s+في\s+(الصف\s+[^.!؟\n]{2,30})"), "في"),
    (re.compile(r"(?:^|\s)ميعادي\s+([^.!؟\n]{2,60})"), "ميعاده"),
    (re.compile(r"(?:^|\s)(?:أنا|انا)\s+بدرس\s+([^.!؟\n]{3,60})"), "بيدرس"),
)

MAX_FACT_CHARS = 120


def extract(text: str) -> list[dict]:
    """بيرجّع قايمة حقائق: {fact, kind, source}."""
    body = str(text or "").strip()
    if not body:
        return []
    found: list[dict] = []
    seen: set[str] = set()
    for pattern, kind in PATTERNS:
        for match in pattern.finditer(body):
            # سؤال مش حقيقة: «هل أنا بحب القهوة؟»
            if body[match.end():match.end() + 1] == "؟":
                continue
            raw = re.split(r"\s+(?:و)?أنا\s|\s+(?:و)?انا\s|،", match.group(1))[0]
            value = re.sub(r"\s+", " ", raw).strip(" ،,.")
            if len(value) < 2 or len(value) > MAX_FACT_CHARS:
                continue
            fact = f"بيحب {value}" if kind == "بحب" else f"{kind} {value}"
            key = fact.replace("أ", "ا").replace("ة", "ه")
            if key in seen:
                continue
            seen.add(key)
            found.append({"fact": fact, "kind": "personal", "source": body[:200]})
    return found
