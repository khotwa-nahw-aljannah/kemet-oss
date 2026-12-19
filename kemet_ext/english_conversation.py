"""محادثة الإنجليزية اليومية: حوار طلب المساعدة، التعارف الأول، الردود القصيرة، طلب إعادة الشرح، وصف
اليوم، التوضيح في الصف، سؤال المتابعة، الإجابة مع سبب، الفرق بين الامتحان والحياة، العبارة الطبيعية
بدل الكتابية، جولة بلا ترجمة فورية، والجسر من الكتاب إلى المحادثة.

بنود دفعة ١٧ chatgpt (high): ٢٢٦٦–٢٣٩٤ (المجموعة المحادثية).
"""
from __future__ import annotations

import re

REGISTERS = ("امتحاني", "محادثي")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def help_dialogue(situation: str) -> dict:
    """٢٢٦٦: موقف يومي، ثم رد الطالب، ثم تصحيح وصياغة طبيعية."""
    s = _w(situation)
    if not s:
        return {"ok": False, "reason": "الحوار يحتاج موقفًا"}
    return {"ok": True, "situation": s, "student_replies": True,
            "correct_after": True, "show_natural_reply": True}


def first_meeting(question: str = "") -> dict:
    """٢٢٦٧: دور شخص يتعرف، سؤال واحد في كل رسالة ومتابعة حسب الإجابة."""
    q = _w(question)
    if q and not q.endswith("?"):
        return {"ok": False, "reason": "سؤال التعارف يجب أن يكون سؤالًا"}
    return {"ok": True, "question": q or "What do you like to do?", "one_at_a_time": True,
            "follow_the_answer": True}


def short_reply_coach(question: str, reply: str = "") -> dict:
    """٢٢٧١: تقييم الرد ثم ردود طبيعية متفاوتة الطول."""
    q = _w(question)
    if not q:
        return {"ok": False, "reason": "المدرب يحتاج سؤالًا"}
    return {"ok": True, "question": q, "reply": _w(reply) or None,
            "grade_reply": True, "offer_lengths": ["قصير", "متوسط", "موسّع"]}


def ask_for_repetition(sentence: str, forms=0) -> dict:
    """٢٢٧٣: التدرب على طلب التكرار أو التوضيح بصيغ مختلفة."""
    s = _w(sentence)
    if not s:
        return {"ok": False, "reason": "التدريب يحتاج جملة"}
    try:
        n = int(forms)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد الصيغ غير صالح"}
    if n < 1:
        return {"ok": False, "reason": "التدريب يحتاج صيغة واحدة على الأقل"}
    return {"ok": True, "sentence": s, "forms": n,
            "targets": ["طلب التكرار", "طلب التوضيح"]}


def describe_day(answers) -> dict:
    """٢٢٧٤: أسئلة متسلسلة ثم ربط الإجابات في وصف قصير."""
    ans = [_w(a) for a in (answers or []) if _w(a)]
    if len(ans) < 2:
        return {"ok": False, "reason": "الوصف يحتاج إجابتين على الأقل"}
    return {"ok": True, "answers": ans, "link_into_short_text": True}


def class_clarification(target: str, teacher_role: bool = True) -> dict:
    """٢٢٧٧: الطالب يسأل عن معنى كلمة أو إعادة نقطة."""
    t = _w(target)
    if not t:
        return {"ok": False, "reason": "التوضيح يحتاج نقطة أو كلمة"}
    return {"ok": True, "target": t, "teacher_role": bool(teacher_role),
            "student_asks": True}


def follow_up_required(answer: str, follow_up: str = "") -> dict:
    """٢٢٨٠: إجابة يومية بشرط سؤال متابعة مناسب."""
    a = _w(answer)
    if not a:
        return {"ok": False, "reason": "اللعبة تحتاج إجابة"}
    f = _w(follow_up)
    if f and not f.endswith("?"):
        return {"ok": False, "reason": "المتابعة يجب أن تكون سؤالًا"}
    return {"ok": True, "answer": a, "follow_up": f or None, "requires_follow_up": True}


def answer_with_reason(answer: str, reason: str = "", connector: str = "because") -> dict:
    """٢٢٨٤: الإجابة مع سبب باستخدام because أو تركيب مناسب."""
    a = _w(answer)
    if not a:
        return {"ok": False, "reason": "التحدي يحتاج إجابة"}
    c = _w(connector)
    if not c:
        return {"ok": False, "reason": "التحدي يحتاج أداة ربط"}
    return {"ok": True, "answer": a, "reason": _w(reason) or None, "connector": c,
            "reason_required": True}


def exam_vs_life(situation: str, exam_form: str = "", chat_form: str = "") -> dict:
    """٢٣٦٠: صياغة امتحانية وأخرى محادثية للموقف نفسه، دون اعتبار إحداهما خاطئة."""
    s = _w(situation)
    if not s:
        return {"ok": False, "reason": "المقارنة تحتاج موقفًا"}
    e, c = _w(exam_form), _w(chat_form)
    if e and c and e == c:
        return {"ok": False, "reason": "الصياغتان متطابقتان فلا مقارنة"}
    return {"ok": True, "situation": s, "registers": list(REGISTERS),
            "exam": e or None, "chat": c or None, "neither_wrong": True}


def natural_not_bookish(sentence: str, natural: str = "") -> dict:
    """٢٣٦٢: صياغة محادثية طبيعية مع توضيح ما تغيّر."""
    s = _w(sentence)
    if not s:
        return {"ok": False, "reason": "المدرب يحتاج جملة مدرسية"}
    n = _w(natural)
    if n and n == s:
        return {"ok": False, "reason": "لم تتغير الصياغة"}
    return {"ok": True, "sentence": s, "natural": n or None, "explain_change": True}


def no_translation_round(turns: int = 1, allow_after: bool = True) -> dict:
    """٢٣٧١: منع الترجمة أثناء الجولة والسماح بشرح بعد انتهائها."""
    try:
        t = int(turns)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد الجولات غير صالح"}
    if t < 1:
        return {"ok": False, "reason": "الجولة تحتاج دورة واحدة على الأقل"}
    return {"ok": True, "turns": t, "translation_during": False,
            "allow_explanation_after": bool(allow_after)}


def book_to_conversation(lesson: str, expressions, situation: str = "") -> dict:
    """٢٣٩٤: تعبيرات من الدرس ثم موقف يومي يستخدمها، ومقارنة الاستعمالين."""
    l = _w(lesson)
    exps = [_w(e) for e in (expressions or []) if _w(e)]
    if not l or not exps:
        return {"ok": False, "reason": "الجسر يحتاج درسًا وتعبيرات"}
    return {"ok": True, "lesson": l, "expressions": exps,
            "situation": _w(situation) or None, "compare_school_and_daily": True}
