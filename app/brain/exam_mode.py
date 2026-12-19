"""وضع الامتحان: تقسيم الوقت · ترتيب الأسئلة · حد الأخطاء (زاوية الأداء والتوقع).

البنود: #C-624 نسبة الإنجاز مقابل الوقت · #C-626 الأسئلة المستهلكة للوقت ·
#G-1819 تمرين علاجي بدل أسئلة زيادة.
"""
from __future__ import annotations

REVIEW_RESERVE = 0.15  # من الوقت للتحقق النهائي


def time_split(minutes: int, questions: int) -> dict:
    """تقسيم وقت الامتحان: دقايق لكل سؤال + احتياطي للمراجعة."""
    minutes, questions = int(minutes or 0), int(questions or 0)
    if minutes <= 0 or questions <= 0:
        return {"per_question": 0.0, "reserve": 0, "note": "محتاج وقت وعدد أسئلة."}
    reserve = int(minutes * REVIEW_RESERVE)
    working = max(1, minutes - reserve)
    return {"per_question": round(working / questions, 1), "reserve": reserve,
            "note": f"خلّي آخر {reserve} دقيقة للمراجعة."}


def order_by_value(items: list[dict]) -> list[dict]:
    """ترتيب الأسئلة: اللي متأكد منه وأعلى درجة الأول، والمشكوك آخر."""
    def key(item):
        sure = 1 if item.get("sure") else 0
        marks = float(item.get("marks") or 1)
        return (-sure, -marks)
    return sorted(items or [], key=key)


def mistake_limit(wrong: int, total: int, limit: float = 0.4) -> dict:
    """لو الأخطاء عدّت الحد: رجوع للأساسيات بدل أسئلة أكتر."""
    wrong, total = int(wrong or 0), int(total or 0)
    if total <= 0:
        return {"share": 0.0, "advice": ""}
    share = round(wrong / total, 2)
    if share >= limit:
        return {"share": share,
                "advice": ("أخطاؤك عدّت الحد — ارجع للأساسيات وتمرين علاجي على "
                           "نوع الغلط الغالب، مش أسئلة أكتر.")}
    return {"share": share, "advice": ""}
