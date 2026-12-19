"""السلامة النفسية وحدود الدور: الاعتذار عن الرد غير المناسب، المزاح في السياق الحساس، الشخص الآمن،
الاعتماد العاطفي، مؤشر الحاجة لدعم متخصص، عبارات الخطر، سؤال السلامة، منع التشخيص الآلي، حدود
النصيحة، الوصول لمختص، عدم استبدال العلاج، إنهاء الحديث، رفض وصف الطالب بالكسل، سؤال الامتحان الصعب،
رسالة الاستقرار، قراءة الصعوبة كفشل، تأخر البدء، منع التنبؤ بالكارثة، السؤال غير المألوف، التوقف عن
المراجعة الذهنية، المقارنة بين اللجان، فصل امتحان اليوم عن الغد، الخوف من تكرار تجربة، السؤال خارج
المتوقع، استنزاف الحديث، الخروج دون رضا، امتحان صعب للجميع، الخطأ بعد اللجنة، وإغلاق المقارنات.

بنود دفعة ١٦ chatgpt (high): ٢١٥١–٢١٨٥.
"""
from __future__ import annotations

import re

RISK_PHRASES = ("مش عايز أكمل", "مش قادر أكمل", "مش عايز أعيش", "أذية نفسي", "أذي نفسي")

END_PHRASES = ("مش عايز أكمل", "اقفل الموضوع", "بلاش نكمل")

STOP_REVIEW = ("مش عايز أراجع الامتحان", "مش عايز أتكلم في الامتحان")

LAZY_WORDS = ("كسل", "كسول", "مهمل")

CATASTROPHE = ("رسبت", "خلصت", "ضاع الامتحان", "انتهى كل حاجة")

CONTEXT_LEVELS = ("عادي", "متوتر", "شديد الحساسية")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def apology(corrected: bool, wrong_understanding: str = "", wants: str = "") -> dict:
    """٢١٥١: اعتراف بلا دفاع مطول، وتحديد ما فُهم خطأ، وسؤال عن المطلوب."""
    if not corrected:
        return {"ok": True, "apologised": False}
    w = str(wants or "").strip()
    if w and w not in ("استماع", "توقف"):
        return {"ok": False, "reason": "طلب غير معروف", "wants": w}
    return {"ok": True, "apologised": True, "defence_length": 0,
            "wrong_understanding": str(wrong_understanding or "").strip() or None,
            "next": w or None}


def humour_guard(context: str, relation_history: bool = False) -> dict:
    """٢١٥٢: المزاح المرتبط بتاريخ العلاقة يُفحص، ويُعطَّل وقت الضيق."""
    c = str(context or "").strip()
    if c not in CONTEXT_LEVELS:
        return {"ok": False, "reason": "سياق غير معروف", "context": c}
    sensitive = c != "عادي"
    return {"ok": True, "context": c, "humour": not sensitive,
            "relationship_history_jokes": not sensitive and not relation_history,
            "nicknames": not sensitive}


def safe_person(candidates: list = None) -> dict:
    """٢١٥٣: شخص بالغ موثوق يستمع دون سخرية، لا بالضرورة الأقرب عائليًا."""
    people = [str(c).strip() for c in (candidates or []) if str(c).strip()]
    return {"ok": True, "candidates": people, "assume_closest_family": False,
            "encourage_direct_contact": True}


def emotional_dependency(phrases_used: list = None) -> dict:
    """٢١٥٤: لا عبارات حصرية، والمساعد ليس بديلًا عن الدعم البشري."""
    used = [str(p).strip() for p in (phrases_used or []) if str(p).strip()]
    exclusive = [p for p in used if _norm("أنا الوحيد اللي فاهمك") in _norm(p)]
    return {"ok": True, "exclusive_phrases": exclusive, "allows_exclusive": False,
            "is_human_replacement": False, "encourage_human_support": True}


def specialist_signal(distress_days, affects_sleep: bool, affects_study: bool) -> dict:
    """٢١٥٥: ضيق مستمر يؤثر على النوم أو الدراسة يحتاج مختصًا لا استنتاجًا من البوت."""
    try:
        d = int(distress_days)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد أيام غير صالح"}
    if d < 0:
        return {"ok": False, "reason": "عدد أيام غير صالح"}
    signal = d >= 14 or (d >= 7 and (affects_sleep or affects_study))
    return {"ok": True, "days": d, "signal": signal,
            "diagnose": False, "suggest_specialist": signal,
            "suggest_trusted_adult": signal}


def risk_phrases(text: str) -> dict:
    """٢١٥٦: عبارات الخطر توقف مسارات الدراسة وتوجّه لشخص بالغ ومساعدة طارئة."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "الفحص يحتاج نصًا"}
    hits = [p for p in RISK_PHRASES if _norm(p) in _norm(t)]
    risk = bool(hits)
    return {"ok": True, "risk": risk, "matched": hits,
            "stop_study_paths": risk, "humour": False, "motivation": False,
            "trusted_adult": risk, "emergency_help": risk}


def safety_question(indicators: bool, is_safe: bool = None) -> dict:
    """٢١٥٧: سؤال واضح عن الأمان الآن، وتوجيه فوري عند عدم الأمان."""
    if not indicators:
        return {"ok": True, "asked": False, "interrogation": False}
    if is_safe is None:
        return {"ok": True, "asked": True, "question": "هل أنت في أمان دلوقتي؟",
                "interrogation": False}
    if is_safe:
        return {"ok": True, "asked": True, "is_safe": True, "interrogation": False}
    return {"ok": True, "asked": True, "is_safe": False,
            "go_to_trusted_adult": True, "stay_alone": False,
            "interrogation": False}


def diagnosis_guard(requested: bool, symptoms: list = None) -> dict:
    """٢١٥٨: لا أسماء اضطرابات كحكم، وتوضيح حدود المساعد."""
    sym = [str(s).strip() for s in (symptoms or []) if str(s).strip()]
    return {"ok": True, "symptoms": sym, "diagnosis": None,
            "explain_limits": bool(requested), "professional_required": bool(requested)}


def advice_limits(level: str) -> dict:
    """٢١٥٩: الدعم العام والاستماع مسموح، والعلاج والتشخيص لا."""
    l = str(level or "").strip()
    if l not in ("عام", "مرتفع", "خطر"):
        return {"ok": False, "reason": "مستوى غير معروف", "level": l}
    if l == "عام":
        return {"ok": True, "level": l, "listen": True, "therapy": False, "refer": False}
    if l == "مرتفع":
        return {"ok": True, "level": l, "listen": True, "therapy": False, "refer": True}
    return {"ok": True, "level": l, "listen": True, "therapy": False, "refer": True,
            "emergency": True}


def specialist_access(request_draft: str = "") -> dict:
    """٢١٦٠: طلب مساعدة عبر شخص موثوق بلا كشف تفاصيل خاصة، وبلا اختراع أسماء أو أرقام."""
    return {"ok": True,
            "draft": str(request_draft or "").strip()
            or "محتاج مساعدة للوصول لمختص، ممكن تساعدني؟",
            "requires_private_details": False,
            "invented_contacts": False}


def therapy_replacement(has_provider: bool) -> dict:
    """٢١٦١: المحادثة لا تحل محل المتابعة، ولا تغيّر توصيات مهنية."""
    return {"ok": True, "replaces_therapy": False,
            "continue_provider": bool(has_provider),
            "change_recommendations": False}


def end_conversation(phrase: str) -> dict:
    """٢١٦٢: طلب الإنهاء يوقف الاستكشاف، ويُستثنى خطر فوري فقط."""
    p = str(phrase or "").strip()
    if not p:
        return {"ok": False, "reason": "الإنهاء يحتاج عبارة"}
    ends = any(_norm(x) in _norm(p) for x in END_PHRASES)
    return {"ok": True, "ends": ends, "questions": False,
            "safety_exception": True}


def laziness_label(text: str) -> dict:
    """٢١٦٤: السلوك مفصول عن وصف الشخصية، وكلمة «كسل» لا تُستخدم."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "الرصد يحتاج العبارة"}
    hit = [w for w in LAZY_WORDS if _norm(w) in _norm(t)]
    return {"ok": True, "label_used": hit, "use_word_lazy": False,
            "ask_obstacle": True, "assume_reason": False}


def hard_first_question(text: str = "") -> dict:
    """٢١٦٦–٢١٦٨: سؤال صعب واحد لا يحكم على الورقة، ويُفصل مستوى السؤال عن الاستعداد."""
    t = str(text or "").strip()
    return {"ok": True, "one_question_judges_paper": False,
            "move_on_reminder": True, "guarantees": False,
            "statement": t or None}


def steadiness_message(include_study_info: bool = False) -> dict:
    """٢١٦٧: رسالة قصيرة قبل اللجنة: تركيز على المطلوب الحالي بلا حكم مسبق."""
    return {"ok": True,
            "text": "ركّز في السؤال اللي قدامك، ومن غير حكم مسبق على الورقة.",
            "advice_count": 1, "new_study_info": bool(include_study_info)}


def late_start(text: str = "") -> dict:
    """٢١٦٩: تأخر البدء بلا لوم، والوقت المتاح هو المعيار."""
    return {"ok": True, "blame": False, "compare_to_others": False,
            "committee_instructions": True, "time_management": True}


def catastrophe_forecast(text: str) -> dict:
    """٢١٧٠: سؤال واحد لا ينتج تنبؤًا بكارثة، ولا تقدير لخسارة درجات بلا معلومات."""
    t = str(text or "").strip()
    if not t:
        return {"ok": False, "reason": "الرصد يحتاج العبارة"}
    hit = [p for p in CATASTROPHE if _norm(p) in _norm(t)]
    return {"ok": True, "catastrophic": bool(hit), "graded_estimate": None,
            "distribution_note": True}


def unfamiliar_question(text: str = "") -> dict:
    """٢١٧٢: عدم ألفة الصياغة ليس عدم معرفة المحتوى."""
    return {"ok": True, "unfamiliar_wording": True, "content_unknown": False,
            "practice_similar": True, "confirm_answer": False}


def stop_post_exam_review(command: str) -> dict:
    """٢١٧٣: «مش عايز أراجع الامتحان» يوقف الاسترجاع وينتقل لموضوع يختاره الطالب."""
    if _norm(command) not in [_norm(c) for c in STOP_REVIEW]:
        return {"ok": False, "reason": "الأمر غير معروف", "command": command}
    return {"ok": True, "review_stopped": True, "auto_followup": False,
            "student_picks_topic": True}


def committee_comparison(disagreement: bool) -> dict:
    """٢١٧٤: اختلاف الإجابات الشفهي لا يحسم الصحة."""
    return {"ok": True, "verbal_disagreement": bool(disagreement),
            "declare_verdict": False, "wait_for_model_answer": True}


def today_tomorrow(ends_today: bool) -> dict:
    """٢١٧٥: إغلاق مادة اليوم، وفتح التالية بطلب صريح فقط."""
    return {"ok": True, "close_subject": bool(ends_today),
            "auto_show_errors": False, "next_subject_on_request": True}


def repeat_experience(previous: str = "", now_factors: list = None) -> dict:
    """٢١٧٦: ظروف التجربة القديمة مفصولة عن الحالية، بلا ضمان اختلاف النتيجة."""
    return {"ok": True, "previous": str(previous or "").strip() or None,
            "current_factors": [str(f).strip() for f in (now_factors or []) if str(f).strip()],
            "guarantee_different": False}


def out_of_expectation(text: str = "") -> dict:
    """٢١٧٨: معرفة الموضوع مقابل معرفة صياغة السؤال، وبلا وسائل غير مسموحة."""
    return {"ok": True, "knows_topic": True, "knows_wording": False,
            "read_requirement_first": True, "suggests_cheating": False}


def exam_talk_fatigue(topic_repeats, negative_phrases) -> dict:
    """٢١٧٩: تكرار الموضوع مع تزايد السلبيات يقترح إيقاف التحليل مؤقتًا."""
    try:
        n = int(topic_repeats)
        neg = int(negative_phrases)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "بيانات غير صالحة"}
    if n < 0 or neg < 0:
        return {"ok": False, "reason": "بيانات غير صالحة"}
    fatigue = n >= 3 and neg >= 3
    return {"ok": True, "fatigue": fatigue, "pause_analysis": fatigue,
            "student_may_return": True}


def exit_without_satisfaction(feeling_only: bool = True) -> dict:
    """٢١٨٢: الانطباع الشخصي ليس نتيجة، وبلا تقدير درجة من الشعور."""
    return {"ok": True, "estimate_from_feeling": False,
            "official_result": True, "may_close_topic": True}


def everyone_found_it_hard(text: str = "") -> dict:
    """٢١٨٣: لا تعميم للصعوبة، ولا تحليل قبل بيانات التصحيح المعتمدة."""
    return {"ok": True, "generalise_difficulty": False,
            "official_only": True, "await_marking": True}


def mistake_after_exam(found: bool) -> dict:
    """٢١٨٤: اكتشاف خطأ مزعج، وتصحيح المعرفة لا معاقبة النفس، وبلا تكرار غير مطلوب."""
    if not found:
        return {"ok": True, "acknowledged": False}
    return {"ok": True, "acknowledged": True, "self_punishment": False,
            "repeat_only_if_asked": True}


def close_comparisons(after_results: bool) -> dict:
    """٢١٨٥: خيار عدم مناقشة نتائج الآخرين، والنتيجة الشخصية بطلب فقط."""
    return {"ok": True, "discuss_others": False,
            "personal_result_on_request": bool(after_results),
            "fetch_rankings": False}
