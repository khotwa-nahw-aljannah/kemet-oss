"""حدود دور كيميت أمام المدرس: فصل تعليمات المدرس عن اقتراحات كيميت، عدم تمثيل المدرس، قسم اقتراح
مستقل، حفظ نص التكليف الأصلي، سياسة عدم حل الواجب بدل الطالب، تعليمات المدرس عن المساعدة، مراجعة
الواجب دون تغيير أسلوب الطالب، تصنيف ما يحتاج سؤال المدرس، وتقرير نهاية الدورة.

بنود دفعة ١٤ chatgpt (high): ١٩٣٦–١٩٤٥.
"""
from __future__ import annotations

import re

SOURCE_LABELS = {"المدرس": "تعليمات المدرس", "كيميت": "اقتراح إضافي من كيميت"}

HELP_POLICIES = ("مسموح", "غير مسموح", "غير معروف")

QUESTION_KINDS = ("سؤال علمي", "سؤال عن قرار المدرس")

FORBIDDEN_PHRASES = ("قال المدرس", "المدرس يريد", "بناءً على رأي المدرس")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def label_source(source: str, text: str) -> dict:
    """١٩٣٦: كل توجيه يحمل مصدره، ولا تغيير لموعد أو نطاق بلا موافقة الطالب."""
    s = str(source or "").strip()
    if s not in SOURCE_LABELS:
        return {"ok": False, "reason": "مصدر توجيه غير معروف", "source": s}
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا توجيه بلا نص"}
    return {"ok": True, "source": s, "label": SOURCE_LABELS[s],
            "text": f"{SOURCE_LABELS[s]}: {str(text).strip()}",
            "changes_requirement": s == "المدرس"}


def no_teacher_impersonation(text: str) -> dict:
    """١٩٣٧: لا نسبة توجيه للمدرس بلا نص موثق منه."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا صياغة بلا نص"}
    bad = [p for p in FORBIDDEN_PHRASES if _norm(p) in _norm(t)]
    if bad:
        return {"ok": False, "reason": "صياغة تنسب للمدرس بلا نص موثق", "phrases": bad,
                "suggestion": "اقتراح للمراجعة وليس تعليمات المدرس"}
    return {"ok": True, "text": t, "impersonates_teacher": False}


def suggestion_section(suggestion: str, original_task: str) -> dict:
    """١٩٣٨: اقتراح كيميت في قسم مستقل، ونص التكليف الأصلي كما هو."""
    if not str(suggestion or "").strip() or not str(original_task or "").strip():
        return {"ok": False, "reason": "القسم يحتاج الاقتراح والتكليف الأصلي"}
    return {"ok": True, "section_title": SOURCE_LABELS["كيميت"],
            "suggestion": str(suggestion).strip(),
            "original_task": str(original_task).strip(),
            "original_modified": False}


def preserve_task(original: str, organised: str = "") -> dict:
    """١٩٣٩: النص الأصلي محفوظ بلا تعديل، والمنظم في حقل منفصل للمقارنة."""
    if not str(original or "").strip():
        return {"ok": False, "reason": "التكليف يحتاج نصه الأصلي"}
    org = str(organised or "").strip()
    return {"ok": True, "original": str(original).strip(), "organised": org or None,
            "original_untouched": True, "comparable": bool(org)}


def homework_policy(is_submission: bool, wants_learning: bool) -> dict:
    """١٩٤١: واجب للتسليم يُراجَع ولا يُحل بدل الطالب، والتعلم له حل تعليمي كامل موسوم."""
    if is_submission:
        return {"ok": True, "mode": "شرح وتوجيه ومراجعة محاولة الطالب",
                "full_solution": False, "label": None}
    if wants_learning:
        return {"ok": True, "mode": "حل تعليمي كامل",
                "full_solution": True,
                "label": "حل تعليمي للتعلم، وليس تسليمًا بدل الطالب"}
    return {"ok": True, "mode": "شرح", "full_solution": False, "label": None}


def help_instructions(policy: str, note: str = "") -> dict:
    """١٩٤٢: تعليمات المدرس عن المساعدة الخارجية تُعرض قبل الاستخدام."""
    p = str(policy or "").strip()
    if p not in HELP_POLICIES:
        return {"ok": False, "reason": "سياسة مساعدة غير معروفة", "policy": p}
    return {"ok": True, "policy": p, "note": str(note or "").strip() or None,
            "show_before_use": True,
            "allow_tools": p == "مسموح"}


def review_without_rewriting(student_answer: str, notes: list = None) -> dict:
    """١٩٤٣: الملاحظات على إجابة الطالب مع إبقاء نصه، والتعديل اقتراح منفصل بسببه."""
    if not str(student_answer or "").strip():
        return {"ok": False, "reason": "المراجعة تحتاج إجابة الطالب"}
    suggestions = []
    for n in notes or []:
        if not isinstance(n, dict):
            continue
        change = str(n.get("change", "")).strip()
        reason = str(n.get("reason", "")).strip()
        if change and reason:
            suggestions.append({"change": change, "reason": reason})
    return {"ok": True, "original": str(student_answer).strip(),
            "suggestions": suggestions, "rewrote_student_text": False}


def classify_question(kind: str, text: str) -> dict:
    """١٩٤٤: سؤال علمي يُشرح، وقرار المدرس يُدرج في قائمة أسئلة بشرية."""
    k = str(kind or "").strip()
    if k not in QUESTION_KINDS:
        return {"ok": False, "reason": "نوع سؤال غير معروف", "kind": k}
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا سؤال بلا نص"}
    return {"ok": True, "kind": k, "text": str(text).strip(),
            "for_human": k == "سؤال عن قرار المدرس"}


def cycle_report(period: str, items: dict) -> dict:
    """١٩٤٥: تقرير نهاية الدورة: ما اكتمل وما لم يصل وما ينتظر توضيح المدرس، بلا حكم على التدريس."""
    if not str(period or "").strip():
        return {"ok": False, "reason": "التقرير يحتاج الفترة"}
    done = [str(x).strip() for x in (items or {}).get("completed", []) if str(x).strip()]
    missing = [str(x).strip() for x in (items or {}).get("missing", []) if str(x).strip()]
    waiting = [str(x).strip() for x in (items or {}).get("awaiting_teacher", [])
               if str(x).strip()]
    return {"ok": True, "period": str(period).strip(), "completed": done,
            "missing": missing, "awaiting_teacher": waiting,
            "judges_teaching_quality": False}
