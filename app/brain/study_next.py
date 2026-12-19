"""الخطوة الجاية: تمرين علاجي مطابق لنوع الغلط + موعد المراجعة (زاوية الأداء).

البنود: #G-1819 تمرين علاجي مطابق لنوع الخطأ · #G-167 الخطوة التالية للحفظ ·
#G-162 مراجعة قبل النسيان بموعد محسوب.
"""
from __future__ import annotations

from app.brain import learning_outcomes

# تمرين مطابق لكل نوع غلط — من غير ما نضيف مهمة كبيرة.
REMEDIAL = {
    "حفظ": ("تسميع قصير: غطّي النص واكتب ٣ أسئلة من الدرس، وبعد ١٠ دقايق جاوبهم "
            "من غير ما تبص. اللي تنساه يرجع للمراجعة."),
    "فهم": ("مثال ومقارنة: اختار مفهومين متشابهين في الدرس واكتب الفرق بينهم في "
            "سطرين، وبعدها فسّر «ليه» النتيجة كده."),
    "تطبيق": ("مسألة محلولة + زيها: امشي على مسألة خطوة خطوة، وبعدها حل مسألة "
              "زيها بنفس الخطوات من غير ما تبص للحل."),
}
# أيام المراجعة المتباعدة (بعد ١ يوم · ٣ · ٧ · ١٦) — قبل النسيان.
SPACING = (1, 3, 7, 16)


def remedial_task(cause: str) -> str:
    """تمرين علاجي مطابق لنوع الغلط — فاضي لو النوع مش محدد."""
    return REMEDIAL.get(str(cause or ""), "")


def next_review(day_index: int) -> int:
    """بعد كام يوم المراجعة الجاية (٠ = أول مرة)."""
    index = max(0, min(int(day_index or 0), len(SPACING) - 1))
    return SPACING[index]


def next_review_for(cause: str, day_index: int = 0) -> dict:
    """المراجعة الجاية + التمرين — الحفظ بيتباعد، والفهم أقرب."""
    days = next_review(day_index)
    if str(cause) == "فهم":
        days = max(1, days - 1)  # الفهم المقلوب محتاج مراجعة أقرب
    return {"days": days, "task": remedial_task(cause)}


def session_summary(*, done: int, missed: int, cause: str = "") -> str:
    """ملخص آخر الجلسة في سطر: اللي خلص، اللي فات، والخطوة الجاية."""
    done = int(done or 0)
    missed = int(missed or 0)
    if done == 0 and missed == 0:
        return ""
    line = f"خلصت {done} وسيبت {missed}."
    plan = next_review_for(cause, 0)
    if plan["task"]:
        line += f" الخطوة الجاية: {plan['task']}"
    line += f" والمراجعة بعد {plan['days']} يوم."
    return line
