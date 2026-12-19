"""تدفّق المحادثة: مقاطعة · تصحيح متأخر · اختصار مفرط (حصاد C-319 · C-320 · C-321).

كل إشارة بتتكشف من كلام الطالب (ومعاه تاريخه لو محتاج)، والسطر بيقول للموديل
يتعامل إزاي — مش رد جاهز.
"""
from __future__ import annotations

CANCEL = ("استنى", "استني", "سيبك", "بلاش", "انسى", "اقفل الموضوع", "بطّل", "بطل",
          "مش عايز أكمل", "كفاية كده")
CORRECTION = ("في الحقيقة", "فى الحقيقه", "تصحيح", "أنا غلطت", "انا غلطت",
              "المعطى الصح", "المعطى غلط", "الرقم الصح", "المسألة فيها", "المسالة فيها",
              "المفروض يكون")
BRIEF_ASK = ("الإجابة بس", "الاجابة بس", "الحل بس", "النتيجة بس", "باختصار شديد",
             "قولي الناتج", "عايز الناتج بس")
CONFUSED = ("مش فاهم", "مش فهمان", "مفهمتش", "مش واضح")


def _hit(text: str, words) -> bool:
    body = str(text or "")
    return any(word in body for word in words)


def cancelled(question: str) -> bool:
    """الطالب بيوقف اللي فات؟"""
    return _hit(question, CANCEL)


def corrects_input(question: str) -> bool:
    """الطالب بيصحح معطى بعد ما خد حل؟"""
    return _hit(question, CORRECTION)


def over_brief(question: str, history: list[str] | None = None) -> bool:
    """طلب إجابة بس، ودلوقتي مش فاهم."""
    if not _hit(question, CONFUSED):
        return False
    return any(_hit(item, BRIEF_ASK) for item in (history or []))


def hint_for(question: str, history: list[str] | None = None) -> str:
    """سطر نظام واحد — فاضي لو مفيش إشارة."""
    parts: list[str] = []
    if cancelled(question):
        parts.append("الطالب بيوقف اللي فات: ابدأ من سؤاله الجديد على طول، ومن غير "
                     "ما تكمّل الرد القديم ولا تلومه.")
    if corrects_input(question):
        parts.append("الطالب بيصحح معطى في السؤال بعد ما خد حل: اعترف بالتغيير صريح، "
                     "وأعد الحساب من المعطى الجديد، وماتعيدش نفس الحل القديم.")
    if over_brief(question, history):
        parts.append("الطالب طلب الإجابة بس قبل كده ودلوقتي مش فاهم: اشرح الخطوات "
                     "باختصار مرتّب من غير ما تعيد الشرح كله.")
    return "\n".join(parts)
