"""اختبارات الاسترجاع: فاصل ما بعد الحصة، مراجعة بداية اليوم، الصفحة البيضاء، التفاصيل من العنوان،
الاسترجاع قبل التلميح، مثال جديد، العلاقات بين الحقائق، الشرح من الذاكرة، تعريف المصطلح من اسمه،
الانتقال بين المقاطع، الترتيب بالكتابة الحرة، الحدود اللفظية، نفي المعلومة، الفرق بين القراءة
والاستدعاء، وهم التعرف، ومقياس المحاولة المستقلة.

بنود دفعة ١٥ chatgpt (high): ١٩٦٥–١٩٩٥.
"""
from __future__ import annotations

import re

RETRIEVAL_MODES = ("صفحة بيضاء", "عنوان فرعي", "مثال جديد", "شرح من الذاكرة",
                   "تعريف من الاسم", "انتقال بين مقاطع", "ترتيب حر", "علاقة بين حقيقتين")

LIMIT_WORDS = ("فقط", "دائمًا", "بشرط", "إلا", "لا", "جميع", "بعض")

NEGATIONS = ("لا", "لم", "ليس", "غير", "ما", "لن")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _tokens(text: str) -> list:
    return [w for w in _norm(text).split() if w]


def after_lesson(lesson_end: str, student_leaves: str = "") -> dict:
    """١٩٦٥: أول استرجاع بعد الحصة، وقابل للتعديل حسب وقت الانصراف."""
    if not str(lesson_end or "").strip():
        return {"ok": False, "reason": "الاسترجاع يحتاج وقت نهاية الحصة"}
    return {"ok": True, "lesson_end": str(lesson_end).strip(),
            "first_retrieval": str(student_leaves or lesson_end).strip(),
            "editable": True}


def morning_question(question: str) -> dict:
    """١٩٦٦: سؤال استرجاع واحد قبل إظهار أي نص."""
    q = str(question or "").strip()
    if not q:
        return {"ok": False, "reason": "لا سؤال بلا نص"}
    return {"ok": True, "question": q, "text_shown_first": False,
            "record_result": True}


def blank_page(lesson_title: str, recalled: str, key_points: list) -> dict:
    """١٩٦٧: إخفاء النص ومقارنة ما تذكره الطالب بالعناصر الأساسية."""
    if not str(lesson_title or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج عنوان الدرس"}
    if not str(recalled or "").strip():
        return {"ok": False, "reason": "لا محاولة استرجاع مسجلة"}
    points = [str(p).strip() for p in (key_points or []) if str(p).strip()]
    if not points:
        return {"ok": False, "reason": "لا عناصر أساسية للمقارنة"}
    missing = [p for p in points if _norm(p) not in _norm(recalled)]
    return {"ok": True, "missing": missing, "hidden_text": True,
            "score": round(100 * (len(points) - len(missing)) / len(points))}


def from_subheading(subheading: str, recalled: list, expected: list) -> dict:
    """١٩٧٠: عنوان فرعي وحده، ثم تقييم النقاط التابعة له."""
    if not str(subheading or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج عنوانًا فرعيًا"}
    exp = [str(e).strip() for e in (expected or []) if str(e).strip()]
    got = [_norm(r) for r in (recalled or []) if str(r).strip()]
    if not exp:
        return {"ok": False, "reason": "لا نقاط متوقعة"}
    return {"ok": True, "subheading": str(subheading).strip(),
            "recalled": [e for e in exp if _norm(e) in got],
            "missed": [e for e in exp if _norm(e) not in got]}


def hint_after_attempt(hint_used: bool, attempt_sent: bool) -> dict:
    """١٩٧١: التلميح بعد المحاولة أو انتهاء المهلة، ويُسجل الاحتياج إليه."""
    if hint_used and not attempt_sent:
        return {"ok": False, "reason": "التلميح قبل المحاولة يفسد القياس",
                "hint_allowed": False}
    return {"ok": True, "hint_used": bool(hint_used),
            "record_need": bool(hint_used), "hint_allowed": True}


def new_example_test(example: str, in_scope: bool, recalled_rule: str = "") -> dict:
    """١٩٧٣: مثال مختلف داخل نطاق القاعدة، ثم استرجاع القاعدة."""
    if not str(example or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج مثالًا"}
    if not in_scope:
        return {"ok": False, "reason": "المثال خارج نطاق القاعدة المقررة"}
    return {"ok": True, "example": str(example).strip(),
            "rule_recalled": str(recalled_rule or "").strip() or None,
            "separate_result": True}


def relation_test(first: str, second: str, relation: str = "") -> dict:
    """١٩٧٥: العلاقة بين حقيقتين تُختبر لا تُفترض."""
    if not str(first or "").strip() or not str(second or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج الحقيقتين"}
    r = str(relation or "").strip()
    return {"ok": True, "facts": [str(first).strip(), str(second).strip()],
            "relation": r or None, "weak_link": not r}


def explain_from_memory(topic: str, explanation: str, key_meanings: list) -> dict:
    """١٩٧٨: شرح بكلمات الطالب مع تقييم المعنى لا الألفاظ."""
    if not str(topic or "").strip() or not str(explanation or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج الموضوع وشرح الطالب"}
    keys = [str(k).strip() for k in (key_meanings or []) if str(k).strip()]
    if not keys:
        return {"ok": False, "reason": "لا معانٍ أساسية للتقييم"}
    missing = [k for k in keys if _norm(k) not in _norm(explanation)]
    return {"ok": True, "missing_meanings": missing,
            "requires_exact_wording": False}


def term_from_name(term: str, definition: str = "", options_shown: bool = False) -> dict:
    """١٩٨٠: اسم المصطلح وحده، ثم تعريف دون اختيارات."""
    if not str(term or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج اسم المصطلح"}
    return {"ok": True, "term": str(term).strip(),
            "definition": str(definition or "").strip() or None,
            "options_shown": bool(options_shown)}


def segment_transition(first_end: str, second_start: str, correct: bool) -> dict:
    """١٩٨٤: سلامة نقطة الانتقال بين مقطعين."""
    if not str(first_end or "").strip() or not str(second_start or "").strip():
        return {"ok": False, "reason": "الاختبار يحتاج نهاية المقطع وبداية التالي"}
    return {"ok": True, "transition_ok": bool(correct),
            "schedule_if_failed": not correct}


def free_order_test(items: list, written: list) -> dict:
    """١٩٨٦: ترتيب بالكتابة الحرة بلا خيارات جاهزة."""
    original = [str(i).strip() for i in (items or []) if str(i).strip()]
    got = [str(i).strip() for i in (written or []) if str(i).strip()]
    if len(original) < 2:
        return {"ok": False, "reason": "الترتيب يحتاج عنصرين على الأقل"}
    if not got:
        return {"ok": False, "reason": "لا ترتيب مكتوب"}
    return {"ok": True, "correct": [_norm(a) for a in original] == [_norm(b) for b in got],
            "given_options": False}


def limit_words(text: str) -> dict:
    """١٩٨٨: ألفاظ الحصر تُستخرج وتُختبر في مواضعها."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "النص مطلوب"}
    found = [w for w in LIMIT_WORDS if _norm(w) in _norm(t)]
    return {"ok": True, "limit_words": found, "test_positions": bool(found)}


def negation_check(statement: str, rewritten: str) -> dict:
    """١٩٨٩: النفي لا يسقط عند إعادة الصياغة."""
    s = str(statement or "").strip()
    if not s:
        return {"ok": False, "reason": "العبارة مطلوبة"}
    def _has_negation(text: str) -> bool:
        words = set(_tokens(text))
        return any(_norm(n) in words for n in NEGATIONS)

    has_neg = _has_negation(s)
    kept = _has_negation(rewritten) if str(rewritten or "").strip() else None
    return {"ok": True, "has_negation": has_neg,
            "negation_kept": kept, "safe": (kept is not False)}


def reading_vs_recall(opened: int, answered: int) -> dict:
    """١٩٩١: فتح المحتوى لا يُحتسب في درجة الإتقان."""
    try:
        o, a = int(opened), int(answered)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد غير صالح"}
    if o < 0 or a < 0:
        return {"ok": False, "reason": "عدد غير صالح"}
    return {"ok": True, "opened": o, "answered": a,
            "mastery_uses": "محاولات الاسترجاع فقط" if a else "لا محاولات بعد",
            "reading_counted": False}


def recognition_illusion(recall_score: float, recognition_score: float) -> dict:
    """١٩٩٢: الفارق بين الاستدعاء والتعرف يُظهر للطالب."""
    try:
        r, c = float(recall_score), float(recognition_score)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "درجة غير صالحة"}
    if not (0 <= r <= 100 and 0 <= c <= 100):
        return {"ok": False, "reason": "درجة خارج النطاق"}
    return {"ok": True, "recall": r, "recognition": c,
            "gap": round(c - r, 1), "illusion": c - r >= 20}


def independent_attempt(used_hint: bool, copied: bool = False) -> dict:
    """١٩٩٥: نسبة الاسترجاع المستقل منفصلة عن الإجابات المدعومة."""
    supported = bool(used_hint) or bool(copied)
    return {"ok": True, "independent": not supported, "supported": supported,
            "counts_in_independent_rate": not supported}
