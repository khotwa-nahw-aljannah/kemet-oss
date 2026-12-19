"""مستوى الشرح: قد إيه نفصّل (زاوية اللغة ومستوى الشرح).

البنود: #G-1565 المستوى من نوع الطلب · #G-1558 «اشرح ببساطة» · #G-1571
الطالب المتقدم بيزهق من الشرح الزيادة · #G-1577 الشرح خطوة بخطوة.

القرار من كلام الطالب نفسه مش من تخمين مستواه:
- **سطر:** «باختصار» · «الجواب بس» · «على السريع».
- **خطوات:** «خطوة بخطوة» · «مش فاهم» · «إزاي أحل».
- **تفصيل:** «بالتفصيل» · «من الأول» · «بالراحة».
- غير كده → **افتراضي** (إجابة مرتّبة من غير إطالة).
"""
from __future__ import annotations

from app.brain import book_index

BRIEF = ("باختصار", "مختصر", "الجواب بس", "على السريع", "سطرين", "من غير شرح")
STEPS = ("خطوة بخطوة", "خطوه بخطوه", "مش فاهم", "مش فاهمه", "وضحلي", "اشرح لي",
         "ازاي احل", "إزاي أحل", "طريقة الحل")
DEEP = ("بالتفصيل", "من الأول", "من الاول", "اشرح بالتفصيل", "كل حاجة",
        "بالراحة", "بالراحه")
ACADEMIC_DEEP = ("لماذا", "علل", "اشرح", "وضح", "قارن")
ACADEMIC_STEPS = ("احسب", "اوجد", "أوجد", "اثبت", "حل")


def level_of(text: str) -> str:
    body = book_index.normalise(text)
    if any(book_index.normalise(word) in body for word in DEEP):
        return "تفصيل"
    if any(book_index.normalise(word) in body for word in BRIEF):
        return "سطر"
    if any(book_index.normalise(word) in body for word in STEPS):
        return "خطوات"
    return "افتراضي"


def hint_for(text: str) -> str:
    """سطر نظام للطول والشكل — فاضي للمستوى الافتراضي."""
    level = level_of(text)
    if level == "سطر":
        return "الطالب عايز الجواب مختصر: جواب في سطر أو اتنين، وبلا مقدمات."
    if level == "خطوات":
        return ("الطالب محتاج خطوات: رتّب الحل خطوة مرقّمة، وخطوة واحدة في كل سطر، "
                "وبلاش شرح جانبي.")
    if level == "تفصيل":
        return ("الطالب طلب تفصيل: ابدأ من الأساسيات، وفسّر كل مصطلح أول مرة، "
                "وقسّم الشرح أجزاء صغيرة.")
    return ""


def level_of_question(question: str) -> str:
    """مستوى الشرح المناسب لسؤال منهجي — من صيغته."""
    body = book_index.normalise(question)
    if any(book_index.normalise(word) in body for word in ACADEMIC_DEEP):
        return "تفصيل"
    if any(book_index.normalise(word) in body for word in ACADEMIC_STEPS):
        return "خطوات"
    return "افتراضي"
