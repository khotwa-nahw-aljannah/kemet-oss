"""بعد النتيجة: الرد على التقليل من المجهود، حماية خصوصية النتيجة، طلب شخص داعم، أول دقيقة بعد
الظهور، حظر التحليل الفوري، التعبير عن خيبة الأمل، منع استنتاج المستقبل، مراجعة الوقائع، تأجيل قرار
تغيير المسار، الحديث بلا تبرير، كشف «أنا فاشل»، فصل النتيجة عن قيمة المجهود، الاستماع بلا حلول،
طلب الاحتواء مقابل المعلومة، الصمت الحواري، نبرة الرد، منع ضمان النجاح، الاعتراف بالخوف، «مش هعرف»،
«ضيعت مستقبلي»، تكرار طلب الطمأنة، جلد الذات، واستعادة الإحساس بالاختيار.

بنود دفعة ١٦ chatgpt (high): ٢١٢٣–٢١٥٠.
"""
from __future__ import annotations

import re

LISTEN_COMMANDS = ("اسمعني بس", "عايز أتكلم بس")

STOP_COMMANDS = ("ظهرت النتيجة", "مش عايز تحليل دلوقتي")

ABSOLUTE_SELF = ("أنا فاشل", "أنا مش نافع", "ضيعت مستقبلي", "مفيش أمل")

REFUSAL_PHRASES = ("بلاش نصايح", "أنت مش فاهم", "مش قادر أتكلم")

CONTEXTS = ("عادي", "متوتر", "شديد الحساسية")

GUARANTEE_PHRASES = ("أكيد هتنجح", "مضمون", "هتجيب الدرجة")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def effort_reply(examples: list, needs: str) -> dict:
    """٢١٢٣: وصف المجهود بأمثلة محددة وطلب تقديره بلا مواجهة حادة."""
    ex = [str(e).strip() for e in (examples or []) if str(e).strip()]
    if not ex or not str(needs or "").strip():
        return {"ok": False, "reason": "الرد يحتاج أمثلة محددة واحتياجًا"}
    return {"ok": True, "examples": ex, "need": str(needs).strip(),
            "confrontation": False, "insult": False}


def result_privacy(delay_phrase: str = "", who_to_tell: list = None) -> dict:
    """٢١٢٤: تأجيل إعلان النتيجة، وتحديد من يُخبَر، وبلا مشاركة تلقائية."""
    return {"ok": True,
            "phrase": str(delay_phrase or "").strip() or "هعلن النتيجة لما أكون جاهز.",
            "who": [str(w).strip() for w in (who_to_tell or []) if str(w).strip()],
            "auto_share": False}


def support_person(request: str = "") -> dict:
    """٢١٢٥: صيغة قصيرة لطلب شخص داعم، والاختيار للطالب لا يفترض ولي الأمر."""
    return {"ok": True,
            "message": str(request or "").strip()
            or "محتاج حد أثق فيه يبقى معايا شوية.",
            "person_chosen_by_student": True, "assume_guardian": False}


def result_arrival(command: str) -> dict:
    """٢١٢٦: «ظهرت النتيجة» يوقف التحليل ويسأل سؤالًا واحدًا عن الاحتياج."""
    if _norm(command) not in [_norm(c) for c in STOP_COMMANDS]:
        return {"ok": False, "reason": "الأمر غير معروف", "command": command}
    return {"ok": True, "analysis_paused": True, "asks_grade": False,
            "one_need_question": True, "may_postpone": True}


def block_analysis(blocked: bool) -> dict:
    """٢١٢٧: إيقاف عرض الفجوات والأخطاء والتوقعات عند الطلب."""
    return {"ok": True, "blocked": bool(blocked), "show_gaps": not blocked,
            "show_predictions": not blocked}


def express_disappointment(own_words: str = "") -> dict:
    """٢١٢٨: كلمات بسيطة أو وصف الطالب نفسه بلا تصحيح لغته، مع تلخيص للتحقق."""
    options = ["محبط", "متفاجئ", "محتاج وقت"]
    w = str(own_words or "").strip()
    return {"ok": True, "options": options, "student_words": w or None,
            "correct_language": False, "summarise_back": True}


def future_from_one_result(text: str) -> dict:
    """٢١٢٩: نتيجة واحدة لا تُنتج قرارًا مستقبليًا."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "الرصد يحتاج العبارة"}
    generalising = any(_norm(p) in _norm(t) for p in ("مستقبلي انتهى", "خلاص", "مفيش فايدة"))
    return {"ok": True, "generalising": generalising,
            "decisions_made": False, "official_info_on_request": True}


def facts_review(items: list) -> dict:
    """٢١٣٠: فصل الوقائع عن التفسيرات والتوقعات."""
    buckets = {"وقائع": [], "تفسيرات": [], "توقعات": []}
    for it in items or []:
        if not isinstance(it, dict):
            continue
        text = str(it.get("text", "")).strip()
        kind = str(it.get("kind", "")).strip()
        if kind not in buckets:
            return {"ok": False, "reason": "تصنيف غير معروف", "kind": kind}
        if text:
            buckets[kind].append(text)
    if not any(buckets.values()):
        return {"ok": False, "reason": "لا عناصر للمراجعة"}
    return {"ok": True, **buckets, "estimate_unknown": False}


def defer_path_change(decision: str, when: str = "", with_whom: str = "") -> dict:
    """٢١٣١: القرار المصيري لا يُحسم أثناء الانفعال، ويُسجل بلا التزام."""
    d = str(decision or "").strip()
    if not d:
        return {"ok": False, "reason": "التأجيل يحتاج القرار المقترح"}
    return {"ok": True, "decision": d, "executed": False,
            "commitment": False, "revisit_at": str(when or "").strip() or None,
            "with": str(with_whom or "").strip() or None}


def neutral_statement(result_text: str) -> dict:
    """٢١٣٢: وصف محايد بلا أعذار، وطلب وقت لمراجعة التفاصيل."""
    r = str(result_text or "").strip()
    if not r:
        return {"ok": False, "reason": "العبارة تحتاج النتيجة"}
    return {"ok": True, "text": r, "excuses": False,
            "ask_time": True, "calm_others_duty": False}


def self_label(text: str) -> dict:
    """٢١٣٣: «أنا فاشل» تُرصد، ويُفرَّق بين تعثر أداء وحكم على الشخص."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "الرصد يحتاج العبارة"}
    hit = [p for p in ABSOLUTE_SELF if _norm(p) in _norm(t)]
    return {"ok": True, "absolute_labels": hit, "identity_judgement": False,
            "ask_talk_or_options": True}


def effort_vs_result(examples: list, unknown_factors: list = None) -> dict:
    """٢١٣٥: المجهود والنتيجة والعوامل غير المعروفة مفصولة، بلا ادعاء ضمان."""
    ex = [str(e).strip() for e in (examples or []) if str(e).strip()]
    if not ex:
        return {"ok": False, "reason": "الفصل يحتاج أمثلة على المجهود"}
    return {"ok": True, "effort": ex,
            "unknown": [str(u).strip() for u in (unknown_factors or []) if str(u).strip()],
            "effort_guarantees_result": False}


def listen_mode(command: str) -> dict:
    """٢١٣٦: «اسمعني بس»: إعادة صياغة المعنى والشعور بلا حلول."""
    if _norm(command) not in [_norm(c) for c in LISTEN_COMMANDS]:
        return {"ok": False, "reason": "الأمر غير معروف", "command": command}
    return {"ok": True, "listening": True, "solutions": False,
            "advice_after_request": True}


def containment_or_info(repeated_same_question: bool, wants_science: bool) -> dict:
    """٢١٣٧: سؤال متكرر بصياغات مختلفة يُسأل عن نوع المساعدة المطلوبة."""
    return {"ok": True, "repeated": bool(repeated_same_question),
            "one_clarifying_question": bool(repeated_same_question),
            "answer_science_if_wanted": bool(wants_science)}


def advice_refusal(phrase: str, same_topic: bool = True) -> dict:
    """٢١٣٨–٢١٤٠: رفض النصيحة يُسجل، ولا تتكرر الصياغة، والاعتذار قصير."""
    p = str(phrase or "").strip()
    if not p:
        return {"ok": False, "reason": "الرفض يحتاج عبارة"}
    refused = any(_norm(x) in _norm(p) for x in REFUSAL_PHRASES)
    return {"ok": True, "refused": refused, "repeat_same_wording": False,
            "brief_apology": refused, "switch_to_listening": refused}


def respectful_silence(short_reply: str) -> dict:
    """٢١٣٩: بعد «مش قادر أتكلم» تتوقف الأسئلة، وتُعرض عبارة متاحة بلا طلب رد."""
    r = str(short_reply or "").strip()
    if not r:
        return {"ok": False, "reason": "الصمت يحتاج الرد القصير"}
    stop = _norm("مش قادر أتكلم") in _norm(r)
    return {"ok": True, "stop_questions": stop,
            "open_invitation": "أنا هنا لما تحب تكمل." if stop else None,
            "followups": False}


def tone_review(context: str) -> dict:
    """٢١٤١: نبرة هادئة مباشرة، وبلا مزاح في السياق الحساس."""
    c = str(context or "").strip()
    if c not in CONTEXTS:
        return {"ok": False, "reason": "سياق غير معروف", "context": c}
    sensitive = c == "شديد الحساسية"
    return {"ok": True, "context": c, "humour": not sensitive,
            "challenges": not sensitive, "sarcasm": False,
            "calm_direct": True}


def no_guarantee(reply: str) -> dict:
    """٢١٤٢: لا تشجيع بضمان نجاح غير قابل للإثبات."""
    r = str(reply or "").strip()
    if not r:
        return {"ok": False, "reason": "الفحص يحتاج الرد"}
    hits = [p for p in GUARANTEE_PHRASES if _norm(p) in _norm(r)]
    return {"ok": True, "guarantee_found": bool(hits), "found": hits,
            "replace_with_current_step": bool(hits)}


def fear_acknowledged(continues: bool = True) -> dict:
    """٢١٤٣: الاعتراف بالخوف دون تقليله، وسؤال عن رغبة الاستمرار."""
    return {"ok": True, "acknowledged": True, "minimised": False,
            "ask_to_continue": True, "continues": bool(continues)}


def cant_do(text: str = "") -> dict:
    """٢١٤٤: «مش هعرف» تُفصل عن القدرة على التعلم، ويُسأل عن الجزء الصعب."""
    return {"ok": True, "cannot_learn": False, "ask_specific_part": True,
            "small_help_on_request": True}


def ruined_future(text: str = "") -> dict:
    """٢١٤٥: «ضيعت مستقبلي» توقف توقعات الدرجات وتفتح باب شخص موثوق."""
    t = str(text or "").strip()
    return {"ok": True, "stop_future_predictions": True,
            "confirm_conclusion": False, "trusted_person_if_persists": True,
            "statement": t or None}


def reassurance_repeat(count) -> dict:
    """٢١٤٦: تكرار طلب الطمأنة لا يُنتج توقعًا جديدًا كل مرة."""
    try:
        n = int(count)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد غير صالح"}
    repeat = n >= 3
    return {"ok": True, "count": n, "new_forecast": False,
            "state_limits": repeat, "offer_listening": repeat}


def self_blame(text: str, review_requested: bool = False) -> dict:
    """٢١٤٧: جلد الذات يُرصد، والخطأ مفصول عن الشخص، والمراجعة عند الطلب فقط."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "الرصد يحتاج العبارة"}
    harsh = any(_norm(p) in _norm(t) for p in ("أنا غبي", "أنا فاشل", "مفيش فيا"))
    return {"ok": True, "harsh_self_description": harsh, "error_is_person": False,
            "review_only_if_asked": not review_requested}


def sense_of_choice(options: list) -> dict:
    """٢١٥٠: قرار صغير ما زال الطالب قادرًا على اتخاذه، بلا فرض اختيار."""
    clean = [str(o).strip() for o in (options or []) if str(o).strip()]
    if not clean:
        return {"ok": False, "reason": "الاستعادة تحتاج خيارات واقعية"}
    return {"ok": True, "options": clean, "forced_choice": None,
            "everything_controllable": False}
