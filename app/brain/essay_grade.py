"""تقييم الإجابة المقالية: ليه الطالب خسر درجات، مش بس كام.

البنود: #C-451 محكمة الإجابة · #C-452 الفرق بين المقبولة والممتازة ·
#C-457 الإجابة الناقصة مش صفر · #C-454 الأخطاء الشكلية اللي تأثر على الوضوح ·
#C-458 تعليق المصحح المختصر بيتترجم · #C-453 اختلاف تقديرين بيتقال صريح.

الطريقة حتمية ومفيش تخمين: بنستخرج **نقاط المفتاح** من نص الإجابة النموذجية،
وبنشوف الطالب غطّى كام منها، وبنفصل بين:
- **تغطية** (كام نقطة من المفتاح موجودة) — دي اللي بتخسر الدرجات.
- **شكل** (مقدمة/ترتيب/طول) — بيفرق في الوضوح مش في المضمون.
- **دليل** (نص أو رقم صفحة) — لو المطلوب فيه دليل.
والنتيجة **ناقصة مش صفر**: الطالب بيعرف إيه اللي جابه وإيه اللي ناقص.
"""
from __future__ import annotations

import re

from app.brain import book_index

BANDS = (("ممتاز", 0.85), ("جيد", 0.65), ("مقبول", 0.45), ("ناقص", 0.0))

MIN_WORDS = 12
STRUCTURE_WORDS = ("أولا", "اولا", "ثانيا", "ثالثا", "أما", "اما", "وفي الختام",
                   "الخلاصة", "إذن", "اذن", "لذلك", "وعليه")
# الدليل = نص شرعي أو إحالة لصفحة. «الشافعي» و«المذهب» مش دليل، دول اسم مذهب.
EVIDENCE = ("قال تعالى", "قال رسول", "رواه", "الحديث", "الآية", "الايه",
            "صلى الله", "تعالى", "صفحة")
PAGE_REF = re.compile(r"\bص\s*[٠-٩\d]")


def key_points(model_answer: str, question: str = "", limit: int = 6) -> list[set]:
    """نقاط المفتاح: جمل الإجابة النموذجية مقسّمة على الوصل والفصل.

    كل نقطة = كلماتها المميزة (اللي مش في السؤال)، عشان نقيس التغطية مش الطول.
    """
    asked = set(book_index.words_of(question))
    body = str(model_answer or "")
    parts = [part.strip() for part in body.replace("؛", "،").replace(".", "،").split("،")]
    points = []
    for part in parts:
        words = {word for word in book_index.words_of(part) if word not in asked}
        if len(words) >= 2:
            points.append(words)
    if not points:
        words = {word for word in book_index.words_of(body) if word not in asked}
        if words:
            points = [words]
    return points[:limit]


def grade(*, question: str, model_answer: str, student_answer: str,
          needs_evidence: bool = False) -> dict:
    """تقدير الإجابة: تغطية + شكل + دليل، والناقص بالتسمية."""
    student = str(student_answer or "")
    student_words = set(book_index.words_of(student))
    points = key_points(model_answer, question)
    covered = [index for index, point in enumerate(points)
               if point and len(point & student_words) >= max(1, len(point) // 2)]
    missing = [index for index in range(len(points)) if index not in covered]
    coverage = round(len(covered) / len(points), 2) if points else 0.0

    text = book_index.normalise(student)
    structure = any(book_index.normalise(word) in text for word in STRUCTURE_WORDS)
    long_enough = len(book_index.words_of(student)) >= MIN_WORDS
    has_evidence = (any(book_index.normalise(word) in text for word in EVIDENCE)
                    or bool(PAGE_REF.search(str(student))))

    # النتيجة = التغطية، والشكل بيزوّد ١٠٪ كحد أقصى، والدليل ٥٪ لو مطلوب.
    score = coverage
    if structure and long_enough:
        score = min(1.0, score + 0.1)
    if needs_evidence:
        score = min(1.0, score + 0.05) if has_evidence else max(0.0, score - 0.05)

    band = next(name for name, floor in BANDS if score >= floor)
    notes = []
    if missing:
        notes.append(f"ناقصك {len(missing)} نقطة من {len(points)}: "
                     + " · ".join(f"نقطة {index + 1}" for index in missing[:4]))
    if not long_enough:
        notes.append(f"إجابتك قصيرة ({len(book_index.words_of(student))} كلمة) — "
                     f"أقل من {MIN_WORDS} كلمة بيصعّب على المصحح يلاقي النقاط.")
    if not structure and len(points) > 1:
        notes.append("مفيش ترتيب واضح — ابدأ بـ«أولًا/ثانيًا» أو «الخلاصة».")
    if needs_evidence and not has_evidence:
        notes.append("المطلوب دليل (آية/حديث/نص) وإجابتك مفيهاش دليل.")
    return {"band": band, "score": round(score, 2), "coverage": coverage,
            "points": len(points), "covered": len(covered),
            "missing_points": missing, "structure": structure,
            "long_enough": long_enough, "evidence": has_evidence,
            "notes": notes}


def translator(comment: str) -> str:
    """تعليق المصحح المختصر (#C-458) → جملة تفهم الطالب يعمل إيه."""
    body = book_index.normalise(comment)
    table = (
        ("ناقص", "الإجابة ناقصة: فيه نقاط من المفتاح مش موجودة — راجع النقاط اللي تحت."),
        ("غير واضح", "الخط/الصياغة مش واضحة: اكتب بخط أوضح وسطر لكل فكرة."),
        ("مكرر", "فيه تكرار: الفكرة اتقالت أكتر من مرة، والإعادة مش بتزوّد درجة."),
        ("مختصر", "الإجابة مختصرة زيادة: اشرح كل نقطة بسطر مش بكلمة."),
        ("خارج الموضوع", "الكلام خرج عن السؤال: ارجع لصيغة السؤال وحدد المطلوب منه."),
        ("راجع", "المصحح بيقول راجع: ارجع للكتاب في النقطة دي تحديدًا."),
    )
    for key, explanation in table:
        if book_index.normalise(key) in body:
            return explanation
    return "التعليق مش واضح — اطلب من المصحح يحدد النقطة اللي خسرت فيها الدرجة."


def two_graders(first: float, second: float, tolerance: float = 0.15) -> str:
    """تقديرين مختلفين (#C-453): بنقول الفرق ونطلب مراجعة تالتة لو كبير."""
    gap = abs(float(first) - float(second))
    if gap <= tolerance:
        return ""
    return (f"فيه اختلاف بين تقديرين ({round(gap * 100)} نقطة مئوية) — ده مش غلطك، "
            "والمطلوب مراجعة تالتة مستقلة قبل ما الدرجة تتثبت.")
