"""أولويات المذاكرة من التحليل: البدء من أين، فصل البدء الفوري عن المراجعة الدورية، الدرس الواحد
لبدء اليوم، خطة درس متعثر، إعادة الترتيب بعد اختبار، التمرين العلاجي، ترتيب المواد، أسئلة أضعف جزئية،
والتوصية الختامية.

بنود دفعة ١٤ جيميناي (high): ١٧٥٩–١٧٧٨.
"""
from __future__ import annotations

import re

PRIORITY_BUCKETS = ("ابدأ به الآن", "مراجعة خفيفة")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def start_order(lessons: list) -> dict:
    """١٧٥٩: ترتيب الدروس حسب وزن الخطأ وأثره، لا حسب فهرس الكتاب."""
    clean = []
    for l in lessons or []:
        if not isinstance(l, dict):
            continue
        name = str(l.get("lesson", "")).strip()
        try:
            weight = float(l.get("weight", l.get("errors", 0)))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "وزن خطأ غير صالح"}
        if name:
            clean.append({"lesson": name, "weight": weight})
    if not clean:
        return {"ok": False, "reason": "لا دروس مسجلة"}
    clean.sort(key=lambda x: -x["weight"])
    return {"ok": True, "order": [c["lesson"] for c in clean], "by_index": False}


def split_priorities(items: list) -> dict:
    """١٧٦٠: قسم «ابدأ به الآن» وقسم «مراجعة خفيفة»."""
    now, light = [], []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        name = str(it.get("lesson", "")).strip()
        bucket = str(it.get("bucket", "")).strip()
        if not name or bucket not in PRIORITY_BUCKETS:
            return {"ok": False, "reason": "بند بلا اسم أو بلا قسم معروف"}
        (now if bucket == "ابدأ به الآن" else light).append(name)
    if not now and not light:
        return {"ok": False, "reason": "لا مهام للأولوية"}
    return {"ok": True, "start_now": now, "light_review": light,
            "start_first": True}


def one_start_lesson(candidates: list) -> dict:
    """١٧٦١: درس واحد فقط لبدء جلسة اليوم."""
    clean = [str(c).strip() for c in (candidates or []) if str(c).strip()]
    if not clean:
        return {"ok": False, "reason": "لا دروس للاختيار"}
    return {"ok": True, "lesson": clean[0], "single": True,
            "open_directly": True}


def rescue_plan(lesson: str, steps: list) -> dict:
    """١٧٦٢: خطة قصيرة متدرجة لدرس متعثر، تنتهي بسؤالين تطبيقيين."""
    if not str(lesson or "").strip():
        return {"ok": False, "reason": "الخطة تحتاج اسم الدرس"}
    clean = [str(s).strip() for s in (steps or []) if str(s).strip()]
    if len(clean) < 2:
        return {"ok": False, "reason": "الخطة تحتاج خطوتين على الأقل"}
    return {"ok": True, "lesson": str(lesson).strip(), "steps": clean,
            "practice_questions": 2, "long_reading": False}


def reprioritise(after_result: dict, old_order: list) -> dict:
    """١٧٦٨: الأولويات تتغير بعد كل اختبار."""
    if not isinstance(after_result, dict):
        return {"ok": False, "reason": "التحديث يحتاج نتيجة"}
    done = str(after_result.get("resolved", "")).strip()
    revealed = str(after_result.get("revealed", "")).strip()
    if not done and not revealed:
        return {"ok": False, "reason": "لا تغيير في الأولويات"}
    order = [str(o).strip() for o in (old_order or []) if str(o).strip()]
    new_order = [o for o in order if _norm(o) != _norm(done)]
    if revealed:
        new_order.insert(0, revealed)
    if not new_order and not revealed:
        return {"ok": False, "reason": "لا تغيير في الأولويات"}
    return {"ok": True, "order": new_order, "removed": done or None,
            "promoted": revealed or None}


def remedial_exercise(target_error: str, exercise: dict) -> dict:
    """١٧٧٠: تمرين واحد مركّز على أصل الخطأ بدل عشرين سؤالًا عشوائيًا."""
    if not str(target_error or "").strip():
        return {"ok": False, "reason": "التمرين يحتاج الخطأ المستهدف"}
    if not isinstance(exercise, dict) or not str(exercise.get("question", "")).strip():
        return {"ok": False, "reason": "لا سؤال في التمرين"}
    return {"ok": True, "target_error": str(target_error).strip(),
            "question": str(exercise["question"]).strip(),
            "explain_steps_first": True, "random_set": False}


def subject_order(subjects: list) -> dict:
    """١٧٧١: ترتيب المواد بالأخطاء والتغطية والوزن، لا بالمزاج."""
    clean = []
    for s in subjects or []:
        if not isinstance(s, dict):
            continue
        name = str(s.get("subject", "")).strip()
        try:
            score = float(s.get("need", 0))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "درجة حاجة غير صالحة"}
        if name:
            clean.append({"subject": name, "need": score})
    if not clean:
        return {"ok": False, "reason": "لا مواد مسجلة"}
    clean.sort(key=lambda x: -x["need"])
    return {"ok": True, "order": [c["subject"] for c in clean], "by_mood": False}


def weakest_part_questions(lesson: str, part: str, questions: list) -> dict:
    """١٧٧٦: أسئلة مراجعة على أضعف جزئية وحدها."""
    if not str(lesson or "").strip() or not str(part or "").strip():
        return {"ok": False, "reason": "الاختيار يحتاج الدرس والجزئية"}
    qs = [str(q).strip() for q in (questions or []) if str(q).strip()]
    if not qs:
        return {"ok": False, "reason": "لا أسئلة لهذه الجزئية"}
    return {"ok": True, "lesson": str(lesson).strip(), "part": str(part).strip(),
            "questions": qs, "all_lesson_questions": False}


def closing_recommendation(analysis: str, priority: str, first_step: str) -> dict:
    """١٧٧٨: التحليل يُختم بأولوية واحدة وخطوة بداية فورية."""
    if not str(analysis or "").strip():
        return {"ok": False, "reason": "لا تحليل بلا نص"}
    if not str(priority or "").strip() or not str(first_step or "").strip():
        return {"ok": False, "reason": "الخاتمة تحتاج أولوية وخطوة"}
    return {"ok": True, "analysis": str(analysis).strip(),
            "priority": str(priority).strip(), "first_step": str(first_step).strip(),
            "single_priority": True}
