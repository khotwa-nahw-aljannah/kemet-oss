"""أرشيف الأخطاء بسببها: يتسجل بسبب، ويتقرا مرتّب، ويرتّب المذاكرة.

البنود: #G-2000 تضمين تصنيف سبب الخطأ في الأرشيف · #G-220 مراجعة سريعة لأخطاء
الامتحانات السابقة · #G-1764 ربط أولوية المذاكرة بنوع الخطأ الغالب.
"""
from __future__ import annotations

from app.brain import learning_outcomes

# وزن نوع الخطأ في أولوية المذاكرة: الفهم بيمنع كل اللي بعده، والتطبيق بعدين.
WEIGHT = {"فهم": 3, "تطبيق": 2, "حفظ": 1, learning_outcomes.UNDECIDED: 0}


def add(*, lesson: str, question: str = "", correct: str = "", student_answer: str = "",
        cause: str = "", date: str = "") -> dict:
    """سجل خطأ واحد — السبب من التحليل لو مش متقال، ومن غير تخمين."""
    label = str(cause or "").strip()
    if not label:
        label = learning_outcomes.classify(question=question, correct=correct,
                                          student_answer=student_answer)["kind"]
    return {"lesson": str(lesson or ""), "question": str(question or ""),
            "cause": label, "date": str(date or ""), "reviewed": False}


def review(records: list[dict], limit: int = 5) -> list[dict]:
    """مراجعة سريعة: كل درس بعدد أخطائه وأنواعها — الأكتر أولًا."""
    per: dict[str, dict] = {}
    for record in records or []:
        lesson = str(record.get("lesson") or "")
        if not lesson:
            continue
        bucket = per.setdefault(lesson, {"lesson": lesson, "count": 0, "causes": {}})
        bucket["count"] += 1
        cause = str(record.get("cause") or learning_outcomes.UNDECIDED)
        bucket["causes"][cause] = bucket["causes"].get(cause, 0) + 1
    ordered = sorted(per.values(), key=lambda item: -item["count"])
    for bucket in ordered:
        bucket["dominant"] = max(bucket["causes"], key=lambda cause: bucket["causes"][cause])
    return ordered[:limit]


def priority(records: list[dict]) -> list[dict]:
    """ترتيب المذاكرة بنوع الخطأ: فهم (٣) ← تطبيق (٢) ← حفظ (١)، ومجموع الدرجات."""
    per: dict[str, float] = {}
    for record in records or []:
        lesson = str(record.get("lesson") or "")
        if not lesson:
            continue
        per[lesson] = per.get(lesson, 0.0) + WEIGHT.get(str(record.get("cause") or ""), 0)
    ranked = sorted(per.items(), key=lambda pair: -pair[1])
    return [{"lesson": lesson, "weight": round(weight, 1)} for lesson, weight in ranked]


def mark_reviewed(records: list[dict], lesson: str) -> list[dict]:
    """تعليم درس كمراجَع — بيتشال من أول القايمة بعد كده."""
    return [{**record, "reviewed": True} if record.get("lesson") == lesson else record
            for record in records or []]
