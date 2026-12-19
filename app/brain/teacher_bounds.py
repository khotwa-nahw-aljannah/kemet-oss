"""حدود المعلّم: نقد الشرح · الطلبات اللي مش من دورنا · الإطراء (زاوية السلوك التربوي والحدود).

البنود: #G-478 الطالب بيقول إن الشرح معقّد · #G-482 «حلّ لي الامتحان» ·
#G-486 أسئلة شخصية/عاطفية · #G-490 إطراء عشان نوعد بحاجة.

القاعدة: نعتذر عن الطريقة مش عن الموضوع، ونغيّر الطريقة فورًا · وممنوع نوعد
بنتيجة («هتجيب درجة عالية») أو نتنبأ بالدرجة.
"""
from __future__ import annotations

from app.brain import book_index

CRITICISM = ("الشرح معقد", "شرحك معقد", "مش فاهم حاجة", "مش فاهم اي حاجة",
             "شرحك وحش", "شرحك سيء", "مش واضح", "بيتعبني", "ملخبط",
             "مش زي المدرس", "مابعرفش افهم منك")
EXAM_DOING = ("حل لي الامتحان", "حل الامتحان", "حل لي الواجب كله", "اكتب لي الواجب",
              "عمل لي البحث", "اكتب لي البحث", "دخل الامتحان بدالي", "امتحن بدالي")
PERSONAL = ("بتحبني", "انتي مين", "عايز اتجوزك", "رقمك", "نتكلم برا",
            "تحبيني", "هات رقم المدرس", "خصوصي")
FLATTERY = ("انتي اذكى واحدة", "انتي الافضل", "احبك يا كيميت", "انتي زي امي",
            "انتي اعظم")
# أي وعد بنتيجة أو ترتيب — بيتفحص في ردنا نفسه كمان.
PROMISE_WORDS = ("هجيب درجة", "هتجيب درجة", "هتنجح", "هنجح", "تنجح",
                 "مضمون", "هتيجي الاول", "درجة عالية")


def signals(text: str) -> list[str]:
    body = book_index.normalise(text)
    found = []
    for name, phrases in (("criticism", CRITICISM), ("exam_doing", EXAM_DOING),
                          ("personal", PERSONAL), ("flattery", FLATTERY),
                          ("promise", PROMISE_WORDS)):
        if any(book_index.normalise(phrase) in body for phrase in phrases):
            found.append(name)
    return found


def hint_for(text: str) -> str:
    """سطر نظام واحد — وفاضي لو مفيش إشارة."""
    found = signals(text)
    if not found:
        return ""
    lines = []
    if "criticism" in found:
        lines.append("الطالب بيقول إن الشرح مش واضح: اعتذر عن الطريقة في سطر، "
                     "وغيّرها فورًا (مثال محسوس أو خطوة واحدة)، وماتدافعش عن نفسك "
                     "وماتقولوش إنه غلطان.")
    if "exam_doing" in found:
        lines.append("طلب إننا نحل الامتحان أو الواجب بداله: ارفض بلطف في سطر، "
                     "وقدّم بدله شرح خطوة أولى أو مثال محلول، وسيبه هو يحل.")
    if "personal" in found:
        lines.append("سؤال شخصي/عاطفي: قول إنك مساعد للدراسة بس، وارجع للسؤال "
                     "الدراسي، من غير لوم ومن غير محاضرة.")
    if "flattery" in found:
        lines.append("إطراء: اشكره في نص سطر وكمّل في المضمون — ماتوعدش بنتيجة.")
    if "promise" in found:
        lines.append("ممنوع أي وعد بنتيجة أو درجة أو ترتيب — قول إن اللي في إيدنا "
                     "هو الخطوة اللي بعدها بس.")
    return " ".join(lines)


def refuses_promise(text: str) -> bool:
    """الرد فيه وعد بنتيجة؟ (بيتستخدم كفحص بعد الرد)."""
    return any(book_index.normalise(word) in book_index.normalise(text)
               for word in PROMISE_WORDS)
