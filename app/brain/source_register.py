"""سجل مصادر إلزامي لكل إجابة تعليمية (طلب من مراجعة Luzia).

كل ادعاء منهجي لازم يبقى وراه مصدر: اسم الكتاب/المنهج + الصف + الوحدة + الصفحة
لو موجودة. ولو مفيش، بنقول «مالقيتش مصدر موثوق» بدل ما يعدّي بصمت.
الفرق عن `quote_check`: ده بيسأل «إيه مصدر الجملة دي أصلًا»، و`quote_check`
بيسأل «الاقتباس حرفي ولا لأ». الاتنين بيكمّلوا بعض.
"""
from __future__ import annotations

import re

NO_SOURCE = "مالقيتش مصدر موثوق للكلام ده في المنهج — خده كاجتهاد مش نقل من كتاب."
CLAIM = re.compile(r"(ص\s*\d+|صفحة\s*\d+|الكتاب بيقول|المنهج بيقول|في المقرر|"
                   r"الباب\s+\S+|الملزمة|المتن بيقول)")
BOOK_KEYS = ("source_name", "book", "doc_id", "subject_name", "subject")
GRADE_KEYS = ("grade", "year", "saf", "cohort")


class RegisterError(ValueError):
    """مدخلات ناقصة."""


def entry_from_hit(hit: dict) -> dict:
    """صف سجل من نتيجة استرجاع — والناقص بيتقال صريح مش بيتخمّى."""
    hit = hit or {}
    book = next((str(hit[key]) for key in BOOK_KEYS if hit.get(key)), "")
    grade = next((str(hit[key]) for key in GRADE_KEYS if hit.get(key)), "")
    unit = str(hit.get("heading") or hit.get("unit") or "")
    page = hit.get("page")
    missing = [name for name, value in (("الكتاب", book), ("الصف", grade),
                                        ("الوحدة", unit), ("الصفحة", page))
               if not value]
    return {"book": book, "grade": grade, "unit": unit, "page": page,
            "missing": missing}


def has_curriculum_claim(text: str) -> bool:
    return bool(CLAIM.search(str(text or "")))


def build(answer_text: str, hits: list[dict] | None = None,
          index: dict | None = None) -> dict:
    """السجل + الادعاءات اللي بلا مصدر.

    `index` هو فهرس الكتب (كتاب/صف/وحدة/صفحة) — لو اتبعت بيتكمّل منه الناقص.
    """
    if index is not None:
        from app.brain import book_index

        sources = [book_index.enrich(hit, index) for hit in (hits or [])]
    else:
        sources = [entry_from_hit(hit) for hit in (hits or [])]
    claim = has_curriculum_claim(answer_text)
    unsupported = bool(claim and not sources)
    return {"sources": sources, "has_claim": claim, "unsupported": unsupported,
            "count": len(sources),
            "line": NO_SOURCE if unsupported else ""}


def describe(register: dict) -> str:
    """سطر المصدر للطالب: الكتاب والصف والوحدة والصفحة، أو التصريح بعدم وجوده."""
    if register.get("unsupported") or not register.get("sources"):
        return register.get("line") or NO_SOURCE
    first = register["sources"][0]
    parts = [first.get("book") or "كتاب غير مسمّى"]
    if first.get("grade"):
        parts.append(f"صف {first['grade']}")
    if first.get("unit"):
        parts.append(f"وحدة {first['unit']}")
    if first.get("page"):
        parts.append(f"ص{first['page']}")
    return "المصدر: " + " · ".join(parts)
