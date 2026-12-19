"""مقاييس الجودة (chatgpt batch 04 medium): ميزانية الخطأ، مقياس الفهم الحقيقي، معدل إعادة
السؤال، تكلفة الإجابة المفيدة، مؤشر الإكمال، مؤشر الاستقلال، ميزان الاختصار، مقياس الوضوح،
اختبار الثبات، كاشف التراجع، نسبة الإصلاح، مؤشر الإزعاج، اختبار الرفض، معدل التصعيد البشري،
نقطة الانسحاب، مؤشر الانتظار، معدل الأسئلة التوضيحية، مؤشر الثقة العملية، مؤشر الحل الناجح،
وكشف التحسين الوهمي.

بنود: ٣٥١، ٣٥٢، ٣٥٤، ٣٥٥، ٣٥٦، ٣٥٨، ٣٥٩، ٣٦١، ٣٦٢، ٣٦٣، ٣٦٥، ٣٦٦، ٣٦٧، ٣٦٩،
٣٧١، ٣٧٤، ٣٧٨، ٣٨٠، ٣٨٤، ٣٩٧.
"""
from __future__ import annotations

import re


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def _pair(a, b, la: str, lb: str):
    try:
        x, y = float(a), float(b)
    except (TypeError, ValueError):
        raise ValueError(f"{la} و{lb} لازم أرقام")
    if x < 0 or y < 0:
        raise ValueError("القيم مش سالبة")
    return x, y


def error_budget(errors, total, budget_pct: float = 2.0) -> dict:
    """٣٥١: ميزانية الخطأ — نسبة الأخطاء مقابل السقف المعلن."""
    try:
        e, t = _pair(errors, total, "الأخطاء", "الإجمالي")
        b = float(budget_pct)
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if t == 0:
        return {"ok": False, "verdict": "الإجمالي لازم أكبر من صفر"}
    pct = round(100 * e / t, 2)
    return {"ok": True, "percent": pct, "budget": b, "within": pct <= b,
            "verdict": f"{pct}٪ أخطاء مقابل سقف {b}٪"}


def understanding_measure(explained_ok: bool, retested_ok: bool) -> dict:
    """٣٥٢: مقياس الفهم الحقيقي — الشرح ثم إعادة الاختبار، مش الشعور بالفهم."""
    real = bool(explained_ok and retested_ok)
    return {"ok": True, "real_understanding": real,
            "verdict": ("فهم حقيقي" if real else
                        "شرح بلا تثبيت" if explained_ok else "لسه ما شرحش")}


def repeat_question_rate(repeats, total) -> dict:
    """٣٥٤: معدل إعادة السؤال — كل ما يعلى معناه الشرح مش موصل."""
    try:
        r, t = _pair(repeats, total, "الإعادات", "الإجمالي")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if t == 0:
        return {"ok": False, "verdict": "الإجمالي لازم أكبر من صفر"}
    pct = round(100 * r / t, 2)
    return {"ok": True, "percent": pct, "high": pct > 20,
            "verdict": f"إعادة سؤال {pct}٪" + (" — الشرح محتاج تبسيط" if pct > 20 else "")}


def helpful_cost(tokens, helped: bool) -> dict:
    """٣٥٥: تكلفة الإجابة المفيدة — التكلفة تتقاس جنب المنفعة."""
    try:
        t = float(tokens)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الرموز لازم رقم"}
    if t < 0:
        return {"ok": False, "verdict": "التكلفة مش سالبة"}
    return {"ok": True, "tokens": t, "helped": bool(helped),
            "verdict": f"{int(t)} رمز" + (" وأفادت" if helped else " وما أفادتش")}


def completion_index(done, started) -> dict:
    """٣٥٦: مؤشر الإكمال — اللي خلص من اللي بدأ."""
    try:
        d, s = _pair(done, started, "المنجز", "المبدوء")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if s == 0:
        return {"ok": False, "verdict": "المبدوء لازم أكبر من صفر"}
    pct = round(100 * d / s, 1)
    return {"ok": True, "percent": pct, "verdict": f"إكمال {pct}٪"}


def independence_index(hints_used, solved_without_help) -> dict:
    """٣٥٨: مؤشر الاستقلال — الحل بلا تلميح هو المقياس."""
    try:
        h, s = _pair(hints_used, solved_without_help, "التلميحات", "الحل المستقل")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    total = h + s
    if total == 0:
        return {"ok": False, "verdict": "مفيش محاولات"}
    pct = round(100 * s / total, 1)
    return {"ok": True, "percent": pct,
            "verdict": f"استقلال {pct}٪ من المحاولات"}


def brevity_balance(words, required_elements) -> dict:
    """٣٥٩: ميزان الاختصار — قصير وكافي، مش قصير وناقص."""
    try:
        w = int(words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الكلمات لازم رقم"}
    need = _list(required_elements)
    if not need:
        return {"ok": False, "verdict": "محتاج العناصر المطلوبة"}
    balanced = 20 <= w <= 120 and len(need) >= 1
    return {"ok": True, "words": w, "elements": len(need), "balanced": balanced,
            "verdict": ("مختصر وكافي" if balanced else
                        "طويل" if w > 120 else "قصير زيادة")}


def clarity_measure(understood, total) -> dict:
    """٣٦١: مقياس الوضوح — نسبة اللي فهموه من أول مرة."""
    try:
        u, t = _pair(understood, total, "الفاهمين", "الإجمالي")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if t == 0:
        return {"ok": False, "verdict": "الإجمالي لازم أكبر من صفر"}
    pct = round(100 * u / t, 1)
    return {"ok": True, "percent": pct, "clear": pct >= 70,
            "verdict": f"وضوح {pct}٪"}


def stability_test(answers) -> dict:
    """٣٦٢: اختبار الثبات — نفس السؤال بنفس الإجابة عبر تشغيلات."""
    ans = [_w(a) for a in (answers or []) if _w(a)]
    if len(ans) < 2:
        return {"ok": False, "verdict": "محتاج إجابتين على الأقل"}
    return {"ok": True, "stable": len(set(ans)) == 1, "variants": len(set(ans)),
            "verdict": ("الإجابة ثابتة" if len(set(ans)) == 1
                        else f"{len(set(ans))} إجابات مختلفة — مش ثابت")}


def regression_detector(before, after) -> dict:
    """٣٦٣: كاشف التراجع — الإصلاح ما يكسرش حاجة كانت شغالة."""
    try:
        b, a = _pair(before, after, "قبل", "بعد")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    return {"ok": True, "before": b, "after": a, "regressed": a < b,
            "verdict": ("تراجع" if a < b else "مفيش تراجع") + f": {b} → {a}"}


def fix_rate(fixed, reported) -> dict:
    """٣٦٥: نسبة الإصلاح — اللي اتصلح من اللي اتبلّغ عنه."""
    try:
        f, r = _pair(fixed, reported, "المصلح", "المبلّغ")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if r == 0:
        return {"ok": False, "verdict": "مفيش بلاغات"}
    pct = round(100 * f / r, 1)
    return {"ok": True, "percent": pct, "verdict": f"إصلاح {pct}٪ من البلاغات"}


def annoyance_index(complaints, sessions) -> dict:
    """٣٦٦: مؤشر الإزعاج — شكاوى لكل جلسة."""
    try:
        c, s = _pair(complaints, sessions, "الشكاوى", "الجلسات")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if s == 0:
        return {"ok": False, "verdict": "الجلسات لازم أكبر من صفر"}
    rate = round(c / s, 3)
    return {"ok": True, "rate": rate, "noisy": rate > 0.1,
            "verdict": f"{rate} شكوى لكل جلسة"}


def refusal_test(correct_refusals, wrong_refusals) -> dict:
    """٣٦٧: اختبار الرفض — الرفض الصح مقابل الرفض غير المستحق منفصلين."""
    try:
        c, w = _pair(correct_refusals, wrong_refusals, "رفض صح", "رفض خاطئ")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    total = c + w
    if total == 0:
        return {"ok": False, "verdict": "مفيش حالات رفض"}
    return {"ok": True, "correct": c, "wrong": w, "precision": round(c / total, 3),
            "verdict": f"{c} رفض صح و{w} رفض خاطئ"}


def escalation_rate(escalated, total) -> dict:
    """٣٦٩: معدل التصعيد البشري — بيتقاس مش بيتخمن."""
    try:
        e, t = _pair(escalated, total, "التصعيدات", "الإجمالي")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if t == 0:
        return {"ok": False, "verdict": "الإجمالي لازم أكبر من صفر"}
    pct = round(100 * e / t, 1)
    return {"ok": True, "percent": pct, "verdict": f"تصعيد {pct}٪ من الحالات"}


def withdrawal_point(signals) -> dict:
    """٣٧١: نقطة الانسحاب — علامات إن الطالب ساب المحادثة."""
    ss = _list(signals)
    if not ss:
        return {"ok": False, "verdict": "محتاج علامات الانسحاب"}
    return {"ok": True, "signs": ss, "withdrawn": len(ss) >= 2,
            "verdict": ("الطالب انسحب — نغيّر الأسلوب" if len(ss) >= 2
                        else "علامة واحدة — نتابع")}


def wait_index(wait_seconds, limit_seconds: float = 8.0) -> dict:
    """٣٧٤: مؤشر الانتظار — زمن الرد مقابل حد مقبول."""
    try:
        w = float(wait_seconds)
        lim = float(limit_seconds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأزمنة لازم أرقام"}
    if w < 0 or lim <= 0:
        return {"ok": False, "verdict": "قيم زمن غير صالحة"}
    return {"ok": True, "wait": w, "limit": lim, "too_slow": w > lim,
            "verdict": f"انتظار {w} ثانية" + (" — أبطأ من الحد" if w > lim else "")}


def clarifying_rate(questions_asked, messages) -> dict:
    """٣٧٨: معدل الأسئلة التوضيحية — كتير منها يعني الطلب مش واضح."""
    try:
        q, m = _pair(questions_asked, messages, "الأسئلة", "الرسائل")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if m == 0:
        return {"ok": False, "verdict": "الرسائل لازم أكبر من صفر"}
    rate = round(q / m, 2)
    return {"ok": True, "rate": rate, "too_many": rate > 0.5,
            "verdict": f"{rate} سؤال توضيحي لكل رسالة"}


def practical_trust(predictions, correct) -> dict:
    """٣٨٠: مؤشر الثقة العملية — التوقعات اللي صدقت فعليًا."""
    try:
        p, c = _pair(predictions, correct, "التوقعات", "الصح")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if p == 0:
        return {"ok": False, "verdict": "مفيش توقعات"}
    pct = round(100 * c / p, 1)
    return {"ok": True, "percent": pct, "trustworthy": pct >= 80,
            "verdict": f"ثقة عملية {pct}٪"}


def success_index(solved, asked) -> dict:
    """٣٨٤: مؤشر الحل الناجح — الطلبات اللي انتهت بحل."""
    try:
        s, a = _pair(solved, asked, "المحلول", "المطلوب")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if a == 0:
        return {"ok": False, "verdict": "مفيش طلبات"}
    pct = round(100 * s / a, 1)
    return {"ok": True, "percent": pct, "verdict": f"حل ناجح {pct}٪"}


def fake_improvement(before, after, held_after: float = None) -> dict:
    """٣٩٧: كشف التحسين الوهمي — التحسن لازم يثبت في اختبار محتفظ به."""
    try:
        b, a = _pair(before, after, "قبل", "بعد")
    except (TypeError, ValueError) as err:
        return {"ok": False, "verdict": str(err)}
    if held_after is None:
        return {"ok": True, "held_out": False,
                "verdict": "تحسن على نفس البيانات بس — محتاج اختبار محتفظ به"}
    try:
        h = float(held_after)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "نتيجة الاختبار المحتفظ به لازم رقم"}
    real = h >= b and a > b
    return {"ok": True, "before": b, "after": a, "held_out": True, "held_after": h,
            "real_improvement": real,
            "verdict": ("تحسن حقيقي" if real else "تحسن وهمي — الاختبار المحتفظ به ماطابقش")}
