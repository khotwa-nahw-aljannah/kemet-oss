"""قراءات من الأداء: تقدير الدرجة · خارج المنهج · أضعف مادة (زاوية الأداء والتوقع).

البنود: #G-1764 أولوية المذاكرة · #G-33 نقاط الضعف من الامتحانات · سؤال خارج
المنهج (#G-45) — وكلها **بلا وعود**: تقدير مش وعد.
"""
from __future__ import annotations

from app.brain import book_index, error_archive

BANDS = (("قوي", 0.8), ("متوسط", 0.6), ("محتاج شغل", 0.0))


def score_estimate(correct: int, total: int) -> dict:
    """تقدير من نتيجة حقيقية — نسبة + band + تنبيه إنه مش وعد."""
    correct, total = int(correct or 0), int(total or 0)
    if total <= 0:
        return {"share": 0.0, "band": "غير معروف", "note": "مفيش نتيجة تتحسب."}
    share = round(correct / total, 2)
    band = next(name for name, floor in BANDS if share >= floor)
    note = ("تقدير من نتيجة واحدة، مش وعد بالدرجة النهائية."
            if total < 20 else "تقدير من نتيجة عيّنة — الدرجة الحقيقية مش مضمونة.")
    return {"share": share, "band": band, "note": note}


def in_syllabus(topic: str, index: dict | None = None) -> dict:
    """الموضوع في الفهرس اللي عندنا؟ لو لأ، بنقولها صريح."""
    index = index if index is not None else book_index.load()
    found = book_index.find(index, topic, limit=1)
    if found:
        return {"state": "في المنهج", "topic": found[0]["topic"],
                "book": found[0]["book"], "page": found[0].get("page")}
    near = book_index.candidates(index, topic, limit=2)
    return {"state": "مش في الفهرس", "near": near}


def weakest_subject(records: list[dict]) -> dict:
    """أضعف مادة من سجل الأخطاء — بعدد الأخطاء المرجّحة بنوعها."""
    ranked = error_archive.priority(records)
    per: dict[str, float] = {}
    for item in ranked:
        family = book_index.family(item["lesson"])
        per[family] = per.get(family, 0.0) + item["weight"]
    if not per:
        return {"subject": "", "weight": 0.0}
    subject, weight = max(per.items(), key=lambda pair: pair[1])
    return {"subject": subject, "weight": round(weight, 1)}
