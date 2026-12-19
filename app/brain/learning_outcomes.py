"""محلل نواتج التعلم: ليه الطالب غلط، وأسلوب الشرح يتغيّر على أساسه.

البند جاي من مراجعة البوت (#G-990 تصنيف الأخطاء · #G-1565 المستوى من نوع الخطأ ·
#G-1764 أولوية المذاكرة بنوع الخطأ · #G-1819 تمرين علاجي مطابق · #G-45 الفرق بين
الحفظ والفهم).

الفكرة: بعد أي اختبار، مش كفاية نقول «٥ من ١٠». بنصنّف الغلط نفسه:
- **حفظ:** المعلومة نفسها مش موجودة (مفيش ولا كلمة من مفتاح الإجابة).
- **فهم:** الكلام موجود بس العلاقة مقلوبة (نفي/عكس/طرفين متبادلين).
- **تطبيق:** عارف المعلومة والخطوات بس التنفيذ غلط (رقم/وحدة/خطوة).
واللي مالوش دليل كفاية بيتقال **غير محدد** — مفيش تخمين.

الخرج بيغيّر أسلوب الشرح في الجلسة الجاية: غلط فهم ← أمثلة وخرايط مقارنة؛
غلط حفظ ← تسميع وتكرار متباعد؛ غلط تطبيق ← خطوات محلولة وتمرين مطابق.
"""
from __future__ import annotations

import re

from app.brain import book_index

KINDS = ("حفظ", "فهم", "تطبيق")
UNDECIDED = "غير محدد"

# الذرات: أي توكن فيه رقم (4H2 · 1902 · 0.5) — الأرقام لوحدها مش كفاية،
# «4H2» و«4O2» ليهم نفس الأرقام ومعنى مختلف.
ATOM = re.compile(r"[\w٠-٩]*[٠-٩\d][\w٠-٩]*")

# أزواج بتقلب المعنى — لو الطالب قال الطرف التاني يبقى فاهم الكلام ومقلوب.
OPPOSITES = (
    ("يزيد", "يقل"), ("زيادة", "نقص"), ("أكبر", "أصغر"), ("اكبر", "اصغر"),
    ("قبل", "بعد"), ("صحيح", "باطل"), ("صحيحة", "خطأ"), ("صح", "خطأ"),
    ("صواب", "خطأ"), ("حلال", "حرام"), ("واجب", "مكروه"), ("مباح", "محرم"),
    ("يجوز", "لا يجوز"), ("مبكر", "متأخر"), ("يذكر", "ينسى"),
    ("ثابت", "متغير"), ("نظري", "عملي"), ("أعلى", "أدنى"),
    ("يذوب", "لا يذوب"), ("يتفاعل", "لا يتفاعل"), ("ينتج", "لا ينتج"),
)
# أزواج الحكم (صح/غلط) — دي وحدها دليل كافي على إن الطالب فاهم ومقلوب،
# حتى لو مفيش كلمة مشتركة، لأن الإجابة نفسها حكم.
JUDGEMENT = (("صحيحة", "خطأ"), ("صح", "خطأ"), ("صواب", "خطأ"), ("صحيح", "باطل"))
NEGATIONS = ("مش", "لا", "غير", "بدون", "ليس", "مالم", "لم")
# رموز حسابية: لو الاتنين فيهم رمز، الاتنين حاولوا يحسبوا → الغلط تنفيذ.
MATH = re.compile(r"[√^|∫π÷×≈≤≥+\-=<>]")

STYLE = {
    "فهم": ("اشرح بأمثلة محسوسة وخريطة مقارنة (ده مقابل ده)، وبلاش سرد طويل. "
            "اسأله سؤال «ليه» قبل ما تدّيه الحكم."),
    "حفظ": ("راجعه بتسميع قصير متكرر: سؤال ← إجابة ← إعادة بعد دقايق، وقسّم "
            "المتن لمقاطع صغيرة. متشرحش من الأول — ثبّت النص."),
    "تطبيق": ("امشي معاه خطوة بخطوة في مسألة محلولة، وبعدها مسألة زيها بنفس "
              "الخطوات، ووقّفه عند كل خطوة يشوف الوحدة والرقم."),
    UNDECIDED: "",
}


def _key_terms(correct: str, question: str) -> set:
    """كلمات مفتاح الإجابة اللي مش موجودة في السؤال نفسه."""
    asked = set(book_index.words_of(question))
    return {word for word in book_index.words_of(correct) if word not in asked}


def _atoms(text: str) -> set:
    """التوكنات اللي فيها رقم: «4H2» و«1902» و«0.5» — مش الأرقام لوحدها."""
    return {atom for atom in ATOM.findall(book_index.normalise(text))
            if any(ch.isdigit() for ch in atom) and len(atom) >= 1}


def _is_list(answer: str) -> bool:
    """إجابة تعداد («أ، ب، ج» أو «أ و ب و ج») — استحضارها ناقص = حفظ."""
    body = str(answer or "")
    return body.count("،") + body.count(",") >= 2 or body.count(" و") >= 2


def _flipped(student: str, correct: str) -> str:
    """الطالب قال الطرف التاني من زوج متضاد؟"""
    student_text = book_index.normalise(student)
    correct_text = book_index.normalise(correct)
    for first, second in OPPOSITES:
        a, b = book_index.normalise(first), book_index.normalise(second)
        if a in correct_text and b in student_text and a not in student_text:
            return f"{first} ↔ {second}"
        if b in correct_text and a in student_text and b not in student_text:
            return f"{second} ↔ {first}"
    correct_negated = any(word in correct_text.split() for word in NEGATIONS)
    student_negated = any(word in student_text.split() for word in NEGATIONS)
    if correct_negated != student_negated:
        return "نفي مقلوب"
    return ""


def _judged(student: str, correct: str) -> bool:
    """الاتنين حكم (صح/غلط) والطالب قلب الحكم — ده فهم مش حفظ."""
    student_text = book_index.normalise(student)
    correct_text = book_index.normalise(correct)
    for first, second in JUDGEMENT:
        a, b = book_index.normalise(first), book_index.normalise(second)
        if (a in correct_text and b in student_text) or (b in correct_text and a in student_text):
            return True
    return False


def classify(*, question: str, correct: str, student_answer: str,
             explanation: str = "") -> dict:
    """نوع الغلط في إجابة واحدة — و«غير محدد» لو مفيش دليل."""
    question = str(question or "")
    correct = str(correct or "")
    student = str(student_answer or "")
    if not correct.strip():
        return {"kind": UNDECIDED, "why": "مفيش إجابة صح للمقارنة", "evidence": []}
    if not student.strip():
        return {"kind": UNDECIDED, "why": "مفيش إجابة من الطالب", "evidence": []}
    keys = _key_terms(correct, question)
    student_words = set(book_index.words_of(student))
    shared = sorted(keys & student_words)
    correct_atoms = _atoms(correct)
    student_atoms = _atoms(student)
    flipped = _flipped(student, correct)
    question_words = set(book_index.words_of(question))
    touches_question = bool(question_words & student_words)

    # ٠) صيغة رياضية في الاتنين: الطالب حسب، فالغلط في التنفيذ مش في الحفظ.
    if MATH.search(correct) and MATH.search(student):
        return {"kind": "تطبيق", "why": "كتب صيغة والناتج مختلف عن المفتاح",
                "evidence": sorted(correct_atoms | student_atoms)[:4]}
    # ١) أرقام/صيغ مختلفة والطالب كتب رقم → التنفيذ غلط مش الحفظ.
    if correct_atoms and student_atoms and correct_atoms != student_atoms:
        return {"kind": "تطبيق",
                "why": "كتب أرقام/صيغ والناتج مختلف عن المفتاح",
                "evidence": sorted(correct_atoms)[:3] + sorted(student_atoms)[:3]}
    # ٢) الكلام مقلوب (نفي أو طرف متضاد) والطالب لامس كلام السؤال → فهم.
    if flipped and (shared or touches_question or _judged(student, correct)):
        return {"kind": "فهم", "why": f"عنده الكلام بس العلاقة مقلوبة ({flipped})",
                "evidence": (shared or sorted(question_words & student_words))[:4]}
    # ٣) مفيش ولا كلمة من مفتاح الإجابة → المعلومة مش مستحضرة.
    if not shared:
        return {"kind": "حفظ", "why": "مفيش أي كلمة من مفتاح الإجابة في إجابته",
                "evidence": sorted(keys)[:4]}
    # ٤) إجابة المفتاح تعداد والطالب جاب جزء → استحضار ناقص.
    if _is_list(correct) and len(shared) < len(keys):
        return {"kind": "حفظ", "why": "المفتاح تعداد والطالب جاب جزء منه",
                "evidence": shared[:4]}
    # ٥) السؤال/الشرح فيه أرقام أو خطوات → التنفيذ.
    if _atoms(explanation) or _atoms(question):
        return {"kind": "تطبيق", "why": "عنده جزء من المفتاح بس التنفيذ ناقص",
                "evidence": shared[:4]}
    return {"kind": "فهم", "why": "عنده جزء من المفردات ومعناها مش مكتمل",
            "evidence": shared[:4]}


def report(attempts: list[dict]) -> dict:
    """تقرير بعد الاختبار: أنواع الغلط + أضعف الدروس + أسلوب الجلسة الجاية."""
    counts = {kind: 0 for kind in KINDS}
    undecided = 0
    rows = []
    weak: dict[str, int] = {}
    for attempt in attempts or []:
        verdict = classify(question=attempt.get("question", ""),
                           correct=attempt.get("correct", ""),
                           student_answer=attempt.get("student_answer", ""),
                           explanation=attempt.get("explanation", ""))
        rows.append({**attempt, **verdict})
        if verdict["kind"] in counts:
            counts[verdict["kind"]] += 1
            topic = str(attempt.get("topic") or attempt.get("bank_name") or "")
            if topic:
                weak[topic] = weak.get(topic, 0) + 1
        else:
            undecided += 1
    total = sum(counts.values())
    dominant = max(counts, key=lambda kind: counts[kind]) if total else UNDECIDED
    if total and counts[dominant] * 2 <= total:
        dominant = UNDECIDED  # مفيش نوع غالب — مفيش داعي نغيّر الأسلوب
    share = round(counts[dominant] / total, 2) if total and dominant in counts else 0.0
    style = STYLE.get(dominant, "")
    return {
        "attempts": len(attempts or []),
        "classified": total,
        "undecided": undecided,
        "counts": counts,
        "dominant": dominant,
        "share": share,
        "weak_topics": sorted(weak.items(), key=lambda pair: -pair[1])[:3],
        "next_style": style,
        "rows": rows,
    }


def style_line(result: dict) -> str:
    """سطر نظام للجلسة الجاية — فاضي لو مفيش نوع غالب."""
    dominant = result.get("dominant") or UNDECIDED
    if dominant not in STYLE or not STYLE[dominant]:
        return ""
    counts = result.get("counts") or {}
    return (f"آخر اختبار: أغلبه غلط {dominant} ({counts.get(dominant, 0)} من "
            f"{result.get('classified', 0)}). أسلوب الشرح المطلوب دلوقتي: "
            f"{STYLE[dominant]}")


STYLE_KEY = "learning_style_last_exam"


async def remember_style(session, user_id, line: str) -> None:
    """حفظ أسلوب الجلسة الجاية — في نفس مخزن حقائق المساعد (مفيش migration)."""
    if not str(line or "").strip():
        return
    from app.brain import assistant_memory

    await assistant_memory.remember(session, str(user_id), line, kind="learning_style",
                                    confidence=0.9, source_message="learning_outcomes")


async def stored_style(session, user_id) -> str:
    """أسلوب الشرح المحفوظ من آخر اختبار — فاضي لو مفيش أو حصل خطأ."""
    try:
        from sqlalchemy import text

        row = (await session.execute(
            text("SELECT fact FROM public.kemet_user_facts "
                 "WHERE user_id = :user AND kind = 'learning_style' "
                 "ORDER BY updated_at DESC LIMIT 1"),
            {"user": str(user_id)})).first()
        return str(row[0]) if row else ""
    except Exception:  # noqa: BLE001 — غياب الجدول مايكسرش الرد
        return ""
