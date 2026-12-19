"""ليلة الامتحان وما حولها: رسالة إغلاق، «مذاكرتش كفاية»، مؤقت التوقف، تضخيم حجم المنهج، محادثة بلا
أسئلة دراسية، دوامة «ماذا لو»، مقياس القلق الاختياري، فصل الحديث عن القلق عن الدراسي، أول رسالة صباح
الامتحان، منع فتح ملفات الخوف، نسيان لحظي، المقارنة بالزملاء والإخوة والسوشيال، فصل قيمة الشخص عن
النتيجة، طلب تخفيف الضغط الأسري، سؤال «هتجيب كام»، طلب الهدوء، والخوف من خيبة الأمل.

بنود دفعة ١٦ chatgpt (high): ٢٠٩٦–٢١٢١.
"""
from __future__ import annotations

import re

MESSAGE_KINDS = ("دراسي", "قلق", "مختلط")

ANXIETY_PHRASES = ("مش عايز أخيب أملهم", "أنا أقل من", "المنهج كله ضاع", "مش فاكر حاجة")

COMPARISON_PHRASES = ("درجات زملائي", "أصحابي جابوا", "أخويا", "دفعتي", "منشور", "مقطع")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def _int(value, label: str, minimum: int = 0) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if n < minimum:
        raise ValueError(f"{label} غير صالح")
    return n


def closing_message(done: list, remaining: list, tomorrow: list = None) -> dict:
    """٢٠٩٦: ما أُنجز وما تبقى وما سيُترك للغد، وقرار التوقف لا يضيع ما تعلمته."""
    d = [str(x).strip() for x in (done or []) if str(x).strip()]
    r = [str(x).strip() for x in (remaining or []) if str(x).strip()]
    t = [str(x).strip() for x in (tomorrow or []) if str(x).strip()]
    if not d and not r:
        return {"ok": False, "reason": "لا شيء لإغلاقه"}
    return {"ok": True, "done": d, "remaining": r, "tomorrow": t,
            "stop_is_loss": False,
            "text": "خلصت النهارده. التوقف مش ضياع للي اتعلمته."}


def not_enough_study(part: str, done_evidence: list = None) -> dict:
    """٢٠٩٧: تحديد الجزء الناقص، وعرض ما أُنجز فعلًا بلا وعد نتيجة."""
    p = str(part or "").strip()
    if not p:
        return {"ok": False, "reason": "التعامل يحتاج تحديد الجزء الناقص"}
    done = [str(x).strip() for x in (done_evidence or []) if str(x).strip()]
    return {"ok": True, "gap": p, "done": done, "guarantee": False,
            "exaggeration": False}


def stop_timer(command: str) -> dict:
    """٢٠٩٨: أمر «خلصت النهارده» يوقف اقتراح مهام جديدة مؤقتًا."""
    c = _norm(command)
    if c not in (_norm("خلصت النهارده"), _norm("خلصت النهاردة")):
        return {"ok": False, "reason": "الأمر غير معروف", "command": command}
    return {"ok": True, "stops_new_tasks": True, "shows_summary": True,
            "leaves_rest_to_student": True}


def scope_inflation(text: str, units_done, units_total) -> dict:
    """٢٠٩٩: تضخيم حجم المنهج يُقابل بعدد الوحدات المنجزة بلا تهويل."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا عبارة بلا نص"}
    try:
        d = _int(units_done, "وحدات منجزة")
        tot = _int(units_total, "وحدات كلية", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if d > tot:
        return {"ok": False, "reason": "عدد الوحدات المنجزة أكبر من الكلي"}
    return {"ok": True, "inflation_detected": _norm("المنهج كله ضاع") in _norm(t),
            "done": d, "total": tot, "percent": round(d / tot * 100)}


def talk_only(command: str) -> dict:
    """٢١٠٠: أمر «عايز أتكلم بس» يستمع ويلخص عاطفيًا بلا أسئلة دراسية."""
    if _norm(command) != _norm("عايز أتكلم بس"):
        return {"ok": False, "reason": "الأمر غير معروف", "command": command}
    return {"ok": True, "listening": True, "emotional_summary": True,
            "study_questions": False}


def what_if_loop(repeats, new_information: bool) -> dict:
    """٢١٠١: تكرار «ماذا لو» بلا معلومة جديدة يعود إلى اللحظة الحالية."""
    try:
        n = _int(repeats, "عدد التكرار")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "repeats": n, "loop": n >= 2 and not new_information,
            "ask_for_new_info": True, "back_to_present": n >= 2 and not new_information}


def anxiety_scale(value, consent: bool) -> dict:
    """٢١٠٢: مقياس اختياري من صفر إلى عشرة، بلا أي استنتاج تشخيصي."""
    try:
        v = _int(value, "درجة التوتر")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if v > 10:
        return {"ok": False, "reason": "الدرجة خارج النطاق", "value": v}
    return {"ok": True, "value": v, "recorded": bool(consent),
            "diagnosis": None, "compares_only_recorded": True}


def classify_message(text: str) -> dict:
    """٢١٠٣: تصنيف الرسالة دراسي/قلق/مختلط، والبدء بالجزء النفسي عند وضوحه."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا رسالة بلا نص"}
    anxious = any(_norm(p) in _norm(t) for p in ANXIETY_PHRASES)
    study = any(_norm(w) in _norm(t) for w in ("سؤال", "مسألة", "اشرح", "احسب", "امتحان"))
    kind = "مختلط" if anxious and study else ("قلق" if anxious else ("دراسي" if study else "دراسي"))
    return {"ok": True, "kind": kind, "start_with_emotion": anxious,
            "practice_before_willing": False}


def exam_day_mode(enabled: bool, requested_info: str = "") -> dict:
    """٢١٠٤–٢١٠٥: وضع يوم الامتحان: تحية قصيرة، معلومات عملية فقط، ولا تقارير تلقائية."""
    if not enabled:
        return {"ok": True, "enabled": False}
    return {"ok": True, "enabled": True, "greeting": "صباح الخير، ربنا معاك",
            "requested_info": str(requested_info or "").strip() or None,
            "auto_reports": False, "auto_weakness_files": False}


def forgot_moment(wants_question: bool) -> dict:
    """٢١٠٦: صعوبة الاستدعاء اللحظية لا تثبت ضياع المعرفة."""
    return {"ok": True, "knowledge_lost": False,
            "optional_question": bool(wants_question),
            "stop_if_declined": True}


def comparison_guard(text: str, mute_for_session: bool = False) -> dict:
    """٢١٠٧–٢١٠٩: رصد المقارنة، إعادة التركيز على الهدف الشخصي، وإغلاق الموضوع."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "لا نص بلا رسالة"}
    hit = [p for p in COMPARISON_PHRASES if _norm(p) in _norm(t)]
    return {"ok": True, "comparison_detected": bool(hit), "matched": hit,
            "show_ranking": False, "muted": bool(mute_for_session),
            "competitive_examples": False}


def selective_comparison(situation: str) -> dict:
    """٢١٠٨: المنشور ليس الصورة الكاملة، ويُسأل عن الواقعة المحددة لا عن إثبات تفوق."""
    s = str(situation or "").strip()
    if not s:
        return {"ok": False, "reason": "المقارنة تحتاج الواقعة"}
    return {"ok": True, "situation": s, "post_is_full_picture": False,
            "ask_for_specific_incident": True, "ask_for_proof_of_superiority": False}


def sibling_comparison(needs_statement: str, mentions_sibling: bool = True) -> dict:
    """٢١١٠: فصل المقارنة بالأخ عن الواقعة الدراسية، ووصف مستقل للاحتياج."""
    n = str(needs_statement or "").strip()
    if not n:
        return {"ok": False, "reason": "المساعدة تحتاج وصفًا للاحتياج"}
    return {"ok": True, "needs": n, "sibling_mentioned": bool(mentions_sibling),
            "rank_family_members": False}


def less_than_cohort(situation: str) -> dict:
    """٢١١١: موقف واحد لا حكم على الشخص، ورد واقعي قصير."""
    s = str(situation or "").strip()
    if not s:
        return {"ok": False, "reason": "الرد يحتاج موقفًا محددًا"}
    return {"ok": True, "situation": s, "judges_person": False,
            "excessive_praise": False}


def report_templates(has_ranking: bool, enough_data: bool = True) -> dict:
    """٢١١٢: تقارير التقدم بلا ترتيب نسبي، والتغير الشخصي فقط عند كفاية البيانات."""
    return {"ok": True, "strip_ranking": True, "had_ranking": bool(has_ranking),
            "show_personal_change": bool(enough_data)}


def social_pressure(post_message: str) -> dict:
    """٢١١٣: فصل محتوى المنشور عن حقيقة المستوى، وإغلاق الموضوع بلا تصفح إضافي."""
    m = str(post_message or "").strip()
    if not m:
        return {"ok": False, "reason": "المنشور يحتاج وصف الرسالة المفهومة"}
    return {"ok": True, "message": m, "is_reality": False,
            "close_topic": True, "suggest_more_scrolling": False}


def person_vs_result(statement: str) -> dict:
    """٢١١٥: تقييم الأداء ليس تقييم الإنسان، بلا عبارات تفوق مضمون."""
    s = str(statement or "").strip()
    if not s:
        return {"ok": False, "reason": "الفصل يحتاج العبارة"}
    return {"ok": True, "statement": s, "result_is_person": False,
            "guaranteed_superiority": False}


def family_request(message: str, short_version: str = "") -> dict:
    """٢١١٦: تقدير الاهتمام ثم الاحتياج الحالي، ونسخة قصيرة للكلام المباشر."""
    m = str(message or "").strip()
    if not m:
        return {"ok": False, "reason": "الطلب يحتاج الرسالة المطلوبة"}
    return {"ok": True, "message": m,
            "short_version": str(short_version or "").strip() or m,
            "starts_with_appreciation": True}


def expected_grade_question() -> dict:
    """٢١١٧: «هتجيب كام»: التوقع غير مضمون ولا درجة مخترعة لإرضاء الأسرة."""
    return {"ok": True, "guarantee": False, "invented_grade": None,
            "redirect_to_preparation": True}


def quiet_request(minutes, draft: str = "") -> dict:
    """٢١١٩: طلب فترة هادئة محددة، ولا إرسال لأي فرد دون طلب صريح."""
    try:
        m = _int(minutes, "دقائق", 1)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "minutes": m,
            "draft": str(draft or "").strip() or f"محتاج {m} دقيقة هدوء لو سمحتم.",
            "sent": False, "student_sets_limits": True}


def fear_of_disappointment(known: str = "", expected: str = "") -> dict:
    """٢١٢٠: الاعتراف بصعوبة الشعور دون تأكيد توقعاته عن رد فعل الأسرة."""
    k = str(known or "").strip()
    e = str(expected or "").strip()
    return {"ok": True, "known": k or None, "expected": e or None,
            "assume_family_reaction": False, "separate_known_from_expected": True}


def post_exam_conversation(message: str = "") -> dict:
    """٢١٢١: جملة لتأجيل مناقشة الدرجة إلى وقت مناسب، والتوقيت للطالب والأسرة."""
    m = str(message or "").strip() or "محتاج وقت أرجع فيه لتفاصيل الامتحان، وبعدها نتكلم في الدرجة."
    return {"ok": True, "message": m, "timing_decided_by": "الطالب والأسرة"}
