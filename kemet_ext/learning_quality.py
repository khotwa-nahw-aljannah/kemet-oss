"""جودة المذاكرة: فجوة الدليل في الفقه، الإهمال المتكرر في القاعدة، التشتت في الأسئلة المركبة، الحفظ
الصمّ عند تغيّر الصياغة، قياس التحسن في فكرة خطأ، الحكم المبدئي عند تركز الأسئلة، البدء بسؤال محلول،
مدة قصيرة عند غياب الرغبة، فصل الرغبة عن التنفيذ، البدء الناقص، الساعات مقابل الدروس، تعريف الإتمام،
ساعات بلا مخرجات، الجلوس مقابل التركيز، وهم القراءة المتكررة، نقاط النقص داخل باب منجز، وتأجيل
التطبيق بعد الشرح.

بنود دفعة ١٥ جيميناي (high): ١٧٩٩–١٩١٣ (المتبقي غير المتداخل).
"""
from __future__ import annotations

import re

COMPLETION_CRITERIA = ("فهم الفكرة", "استرجاعها", "حل أسئلة عليها")

LOST_HOURS_CAUSES = ("إعادة قراءة", "تشتت", "تردد")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _pct(value, label: str = "نسبة") -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالحة")
    if not 0 <= v <= 100:
        raise ValueError(f"{label} خارج النطاق")
    return v


def evidence_gap(ruling_accuracy, evidence_accuracy) -> dict:
    """١٧٩٩: دقة الحكم مقابل دقة إرفاق الدليل، مع توجيه لسؤالين على الدليل."""
    try:
        r = _pct(ruling_accuracy, "دقة الحكم")
        e = _pct(evidence_accuracy, "دقة الدليل")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "ruling": r, "evidence": e, "gap": round(r - e, 1),
            "gap_found": r - e >= 15, "practice_questions": 2}


def repeated_neglect(rule: str, current_errors: int, previous_errors: int,
                     hasty: bool = False) -> dict:
    """١٨٠٠: نفس القاعدة تتعثر مرة أخرى، مع تمييز التسرع من سوء الفهم."""
    if not str(rule or "").strip():
        return {"ok": False, "reason": "الرصد يحتاج اسم القاعدة"}
    try:
        c = int(current_errors)
        p = int(previous_errors)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد أخطاء غير صالح"}
    repeated = c > 0 and p > 0
    return {"ok": True, "rule": str(rule).strip(), "repeated": repeated,
            "cause": "تسرع" if hasty else "سوء فهم",
            "quick_check_question": 1 if repeated else 0}


def compound_distraction(parts: list) -> dict:
    """١٨٠٢: أي شق من السؤال المركب يتكرر فيه النقص."""
    rows = []
    for p in parts or []:
        if not isinstance(p, dict):
            continue
        name = str(p.get("part", "")).strip()
        try:
            lost = float(p.get("lost", 0))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "نقص غير صالح"}
        if name:
            rows.append({"part": name, "lost": lost})
    if len(rows) < 2:
        return {"ok": False, "reason": "السؤال المركب يحتاج شقين على الأقل"}
    rows.sort(key=lambda r: -r["lost"])
    return {"ok": True, "weakest_part": rows[0]["part"], "total_lost": sum(r["lost"] for r in rows),
            "decompose_before_answering": True}


def rote_memorisation(direct_accuracy, rephrased_accuracy) -> dict:
    """١٨٠٥: انخفاض الدقة عند تغيّر الصياغة يعني حفظًا أصمّ."""
    try:
        d = _pct(direct_accuracy, "دقة مباشرة")
        r = _pct(rephrased_accuracy, "دقة معاد صياغتها")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "direct": d, "rephrased": r, "drop": round(d - r, 1),
            "rote": d - r >= 20, "test_one_question": d - r >= 20}


def error_improvement(history: list) -> dict:
    """١٨١٣: تتبع دقة نفس فكرة الخطأ عبر الزمن."""
    vals = []
    for h in history or []:
        try:
            vals.append(_pct(h, "دقة"))
        except ValueError as exc:
            return {"ok": False, "reason": str(exc)}
    if len(vals) < 2:
        return {"ok": False, "reason": "التحسن يحتاج محاولتين على الأقل"}
    change = round(vals[-1] - vals[0], 1)
    return {"ok": True, "change": change, "improved": change >= 10,
            "still_stuck": change < 0, "evidence": vals}


def narrow_judgement(topics_covered: list) -> dict:
    """١٨٢٤: التقييم المبني على نقطة واحدة يُوسم مبدئيًا."""
    topics = [str(t).strip() for t in (topics_covered or []) if str(t).strip()]
    if not topics:
        return {"ok": False, "reason": "لا نقاط مغطاة"}
    narrow = len(topics) < 3
    return {"ok": True, "topics": topics, "provisional": narrow,
            "suggest_other_angle": narrow}


def start_with_solved(question: str) -> dict:
    """١٨٥٣: البدء بسؤال محلول واضح لاستعادة الإيقاع."""
    q = str(question or "").strip()
    if not q:
        return {"ok": False, "reason": "البدء يحتاج سؤالًا محلولًا"}
    return {"ok": True, "question": q, "read_steps_first": True,
            "then_simple_practice": True}


def fixed_short_session(minutes: int, known_before: bool = True) -> dict:
    """١٨٥٤: مدة قصيرة معلومة مسبقًا، ولا إطالة قسرية بعدها."""
    try:
        m = int(minutes)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "مدة غير صالحة"}
    if m <= 0:
        return {"ok": False, "reason": "مدة غير صالحة"}
    return {"ok": True, "minutes": m, "known_before": bool(known_before),
            "forced_extension": False, "whole_curriculum_thoughts": False}


def desire_vs_execution(step: str) -> dict:
    """١٨٦٢: الرغبة غير مطلوبة للبدء، والمراجعة بعد دقائق من العمل."""
    s = str(step or "").strip()
    if not s:
        return {"ok": False, "reason": "البدء يحتاج خطوة عملية"}
    return {"ok": True, "step": s, "desire_required": False,
            "review_after_minutes": 5}


def incomplete_start(step: str, focus_level: str = "متوسط") -> dict:
    """١٨٦٩: بداية غير مثالية مقبولة، والتقييم بعد دقائق."""
    s = str(step or "").strip()
    if not s:
        return {"ok": False, "reason": "البداية الناقصة تحتاج خطوة صغيرة"}
    if focus_level not in ("مرتفع", "متوسط", "محدود"):
        return {"ok": False, "reason": "مستوى تركيز غير معروف", "focus": focus_level}
    return {"ok": True, "step": s, "focus": focus_level,
            "requires_perfect_state": False, "review_after_minutes": 5}


def hours_vs_lessons(hours, completed: int, lost_cause: str = "") -> dict:
    """١٨٩٧: الساعات مقابل ما اكتمل فعلًا، وأين ذهبت الساعات."""
    try:
        h = float(hours)
        c = int(completed)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "بيانات غير صالحة"}
    if h < 0 or c < 0:
        return {"ok": False, "reason": "بيانات غير صالحة"}
    cause = str(lost_cause or "").strip()
    if cause and cause not in LOST_HOURS_CAUSES:
        return {"ok": False, "reason": "سبب ضياع غير معروف", "cause": cause}
    efficiency = round(c / h, 2) if h else None
    return {"ok": True, "hours": h, "completed": c, "per_hour": efficiency,
            "lost_cause": cause or None,
            "next_measure": "النتيجة لا الوقت"}


def true_completion(criteria_met: list) -> dict:
    """١٨٩٨: الإتمام الحقيقي بفهم واسترجاع وحل، لا بقراءة عابرة."""
    met = [_norm(c) for c in (criteria_met or []) if str(c).strip()]
    missing = [c for c in COMPLETION_CRITERIA if _norm(c) not in met]
    return {"ok": True, "complete": not missing, "missing": missing,
            "reading_alone_is_not_completion": True}


def hours_without_output(sessions: list) -> dict:
    """١٨٩٩: الجلسات التي تنتهي بلا مخرج واضح."""
    if not isinstance(sessions, list) or not sessions:
        return {"ok": False, "reason": "لا جلسات مسجلة"}
    empty = 0
    for s in sessions:
        if not isinstance(s, dict):
            return {"ok": False, "reason": "جلسة غير مفهومة"}
        if not str(s.get("output", "")).strip():
            empty += 1
    return {"ok": True, "sessions": len(sessions), "without_output": empty,
            "needs_goal_per_session": empty > 0}


def sitting_vs_focus(total_minutes, distracted_minutes) -> dict:
    """١٩٠١: الزمن الصافي مقابل الشرود."""
    try:
        t = float(total_minutes)
        d = float(distracted_minutes)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "دقائق غير صالحة"}
    if d < 0 or t < 0 or d > t:
        return {"ok": False, "reason": "دقائق غير صالحة"}
    net = t - d
    return {"ok": True, "total": t, "distracted": d, "net": net,
            "focus_ratio": round(net / t, 2) if t else None}


def rereading_illusion(readings: int, applications: int) -> dict:
    """١٩٠٣: القراءة المتكررة بلا تطبيق ليست إنجازًا."""
    try:
        r = int(readings)
        a = int(applications)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد غير صالح"}
    if r < 0 or a < 0:
        return {"ok": False, "reason": "عدد غير صالح"}
    ratio = round(a / r, 2) if r else None
    return {"ok": True, "readings": r, "applications": a, "ratio": ratio,
            "illusion": r > 0 and a == 0, "replace_with_recall": a == 0}


def gaps_in_completed_chapter(chapter: str, headings: list, applied: list) -> dict:
    """١٩٠٤: نقاط داخل باب منجز بلا تطبيق كافٍ."""
    if not str(chapter or "").strip():
        return {"ok": False, "reason": "الفحص يحتاج اسم الباب"}
    heads = [str(h).strip() for h in (headings or []) if str(h).strip()]
    done = [_norm(a) for a in (applied or []) if str(a).strip()]
    if not heads:
        return {"ok": False, "reason": "لا عناوين للباب"}
    missing = [h for h in heads if _norm(h) not in done]
    return {"ok": True, "chapter": str(chapter).strip(), "gaps": missing,
            "close_only_after_fill": bool(missing)}


def application_after_explanation(explained: list, applied: list) -> dict:
    """١٩١٣: كل جزء مشروح يحتاج تطبيقًا فوريًا قصيرًا."""
    ex = [str(e).strip() for e in (explained or []) if str(e).strip()]
    ap = [_norm(a) for a in (applied or []) if str(a).strip()]
    if not ex:
        return {"ok": False, "reason": "لا أجزاء مشروحة"}
    pending = [e for e in ex if _norm(e) not in ap]
    return {"ok": True, "pending_application": pending,
            "immediate_practice": bool(pending)}
