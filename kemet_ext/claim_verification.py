"""التحقق من الادعاءات (gemini 18، ٢٦ بندًا): استثناء صريح، تكرار الفكرة في مصدر ثاني،
وضوح السبب والنتيجة، الحالات المتعددة، جودة لغة الصفحة، نوع المصدر (تعليمي/خبري)،
أرقام مساندة، تعليقات مدمجة، إخلاء مسؤولية، اتساق المصطلح في الصفحة، ادعاء السرية،
أسعار وقرارات اقتصادية، ربط المناسبات والظواهر، نتيجة رياضية، احتمال مقابل قاعدة،
خيارات متقاربة، سياق زمني ناقص، مقتطف واحد لا يكفي، «غير مؤكد» كقيمة علمية، حدود
ما تم فحصه، رقم بيولوجي، تحويل النسب، خطأ شائع، مؤكد مقابل قيد التحقق، علاقة
المتغيرات، وتجربة فردية.

القاعدة: «مش متأكد» قيمة علمية، والحدود تتقال في آخر الرد.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _lst(v) -> list:
    return [_w(x) for x in (v or []) if _w(x)]


def explicit_exception(rule: str, exceptions) -> dict:
    """٢٢٨٢: استثناء صريح بيقيّد القاعدة."""
    r = _w(rule)
    ex = _lst(exceptions)
    if not r:
        return {"ok": False, "verdict": "محتاج القاعدة"}
    if not ex:
        return {"ok": True, "constrained": False,
                "verdict": "مفيش استثناء في النص — القاعدة مطلقة زي ما هي"}
    return {"ok": True, "constrained": True, "exceptions": ex,
            "verdict": f"القاعدة مقيّدة بـ{len(ex)} استثناء: {'، '.join(ex)}"}


def second_source(claim: str, sources) -> dict:
    """٢٢٨٣: قابلية تكرار الفكرة في مصدر ثاني."""
    c = _w(claim)
    ss = _lst(sources)
    if not c:
        return {"ok": False, "verdict": "محتاج الادعاء"}
    if len(ss) < 2:
        return {"ok": True, "repeatable": False,
                "verdict": f"الادعاء من {len(ss) or 'صفر'} مصدر — محتاج مصدر تاني قبل الجزم"}
    return {"ok": True, "repeatable": True, "sources": ss,
            "verdict": f"الادعاء متكرر في {len(ss)} مصادر"}


def cause_effect_clarity(first: str, second: str, stated_causal: bool) -> dict:
    """٢٢٩٧: الفرق بين السبب والنتيجة في النص."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الجملتين"}
    if not stated_causal:
        return {"ok": False, "verdict": "الجملة بتربط أمرين كأنهم سبب ونتيجة والنص مش بيقول كده"}
    return {"ok": True, "cause": a, "effect": b, "verdict": "العلاقة السببية منصوصة"}


def branching_cases(cases) -> dict:
    """٢٣٠١: الحالات المتعددة عند وجود أكثر من احتمال."""
    cs = _lst(cases)
    if not cs:
        return {"ok": False, "verdict": "مفيش حالات"}
    if len(cs) == 1:
        return {"ok": True, "cases": cs, "verdict": "حالة واحدة — مفيش تفرع"}
    return {"ok": True, "cases": cs,
            "verdict": f"{len(cs)} حالات: {'، '.join(cs)} — كل حالة بحكمها"}


def language_quality(errors: int, words: int, limit: float = 0.03) -> dict:
    """٢٣٠٦: وضوح لغة الصفحة وخلوها من الركاكة."""
    try:
        e, w_ = int(errors), int(words)
        l = float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if w_ < 1 or e < 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    share = e / w_
    return {"ok": share <= l, "share": round(share, 3),
            "verdict": (f"{round(share * 100, 1)}% أخطاء لغوية — الصفحة ركيكة، ما تعتمدهاش مصدرًا"
                        if share > l else "لغة الصفحة سليمة")}


def source_style_kind(kind: str) -> dict:
    """٢٣١٣: موقع تعليمي مقابل خبر سريع."""
    k = _w(kind)
    table = {"تعليمي": "شرح منظم بمصادر — يصلح للفهم",
             "خبري": "تغطية أولية سريعة — يتحقق من مصدر آخر",
             "مدونة": "رأي شخصي — مش مرجع"}
    if k not in table:
        return {"ok": False, "kinds": list(table), "verdict": "نوع مصدر غير معروف"}
    return {"ok": True, "kind": k, "use": table[k], "verdict": f"{k}: {table[k]}"}


def numbers_support(claim: str, numbers) -> dict:
    """٢٣١٤: أرقام أو جداول مساندة مقابل كلام إنشائي."""
    c = _w(claim)
    ns = _lst(numbers)
    if not c:
        return {"ok": False, "verdict": "محتاج الادعاء"}
    if not ns:
        return {"ok": False, "verdict": "كلام عام بلا أرقام أو شواهد — ما يتبنيش عليه حكم"}
    return {"ok": True, "numbers": ns, "verdict": f"{len(ns)} رقم مساند"}


def mixed_comments(comments) -> dict:
    """٢٣١٨: تعليقات أو آراء مدمجة بالمتن بلا توثيق."""
    cs = _lst(comments)
    if not cs:
        return {"ok": True, "mixed": False, "verdict": "مفيش تعليقات مدمجة"}
    return {"ok": True, "mixed": True, "comments": cs,
            "verdict": f"{len(cs)} رأي/تعليق مدمج — يتفصل عن المتن الموثق"}


def disclaimer_check(page_text: str) -> dict:
    """٢٣٢٠: إخلاء مسؤولية أو تنبيه على طبيعة المحتوى."""
    t = _w(page_text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    markers = ("للتجربة", "رأي شخصي", "غير نهائي", "تجريبي", "إخلاء مسؤولية")
    hit = [m for m in markers if m in t]
    if hit:
        return {"ok": True, "disclaimer": True, "markers": hit,
                "verdict": "الصفحة فيها تنبيه على طبيعة المحتوى — يتقال للطالب"}
    return {"ok": True, "disclaimer": False, "verdict": "مفيش تنبيه على المحتوى"}


def page_term_consistency(terms) -> dict:
    """٢٣٢٢: اتساق المصطلحات داخل الصفحة الواحدة."""
    ts = _lst(terms)
    if len(ts) < 2:
        return {"ok": False, "verdict": "محتاج مصطلحين على الأقل"}
    stems = {}
    for t in ts:
        stems.setdefault(t[:3], []).append(t)
    conflict = {k: v for k, v in stems.items() if len(v) > 1}
    return {"ok": not conflict, "conflict": conflict,
            "verdict": (f"{len(conflict)} مفهوم بأكتر من مصطلح في نفس الصفحة" if conflict
                        else "المصطلحات متسقة")}


def secrecy_appeal(text: str) -> dict:
    """٢٣٣٩: ادعاء «سرّي» أو «مسرّب» لإضفاء مصداقية."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    markers = ("سري", "مسرب", "محذوف سريعًا", "قبل الحذف", "ممنوع النشر")
    hit = [m for m in markers if m in t]
    if hit:
        return {"ok": False, "appeal": hit,
                "verdict": "الادعاء بيستغل السرية كمصداقية — ما يتنقلش قبل التحقق"}
    return {"ok": True, "verdict": "مفيش استغلال للسرية"}


def price_claim(claim: str, official_source: bool = False) -> dict:
    """٢٣٤٠: أسعار أو قرارات اقتصادية متداولة."""
    c = _w(claim)
    if not c:
        return {"ok": False, "verdict": "محتاج الادعاء"}
    if official_source:
        return {"ok": True, "verified": True, "verdict": "السعر/القرار من جهة رسمية"}
    return {"ok": True, "verified": False,
            "verdict": "سعر/قرار متداول بلا جهة رسمية — يتأكد من المصدر الرسمي قبل نقله"}


def occasion_rumor(claim: str, linked_to: str = "") -> dict:
    """٢٣٤٤: شائعة تربط مناسبة أو ظاهرة طبيعية بادعاء غريب."""
    c = _w(claim)
    if not c:
        return {"ok": False, "verdict": "محتاج الادعاء"}
    l = _w(linked_to)
    return {"ok": True, "linked_to": l or None,
            "verdict": "ربط مناسبة/ظاهرة بادعاء — يحتاج دليلًا علميًا مش حماسًا موسميًا"}


def sports_claim(claim: str, official: bool = False) -> dict:
    """٢٣٤٨: نتيجة أو خبر رياضي متداول."""
    c = _w(claim)
    if not c:
        return {"ok": False, "verdict": "محتاج الخبر"}
    if official:
        return {"ok": True, "verified": True, "verdict": "النتيجة من مصدر رسمي"}
    return {"ok": True, "verified": False,
            "verdict": "نتيجة رياضية غير مؤكدة — تتأكد من المصدر الرسمي"}


def probability_vs_rule(statement: str, is_rule: bool) -> dict:
    """٢٣٦٤: «احتمال وارد» مقابل «قاعدة مطردة»."""
    s = _w(statement)
    if not s:
        return {"ok": False, "verdict": "محتاج العبارة"}
    if is_rule:
        return {"ok": True, "kind": "قاعدة", "verdict": "العبارة قاعدة مطردة"}
    return {"ok": True, "kind": "احتمال",
            "verdict": "حالة نادرة/احتمال ثانوي — ما تتعرضش كقاعدة عامة"}


def close_options(options) -> dict:
    """٢٣٦٦: خيارات متعددة متقاربة — سبب عدم الجزم."""
    opts = [_w(o) for o in (options or []) if _w(o)]
    if len(opts) < 2:
        return {"ok": False, "verdict": "محتاج خيارين على الأقل"}
    return {"ok": True, "options": opts, "certainty": "منخفض",
            "verdict": f"{len(opts)} احتمالات متقاربة — الجزم غير ممكن، يتقال السبب"}


def time_context(claim: str, has_date: bool) -> dict:
    """٢٣٦٧: أثر نقص السياق الزمني على دقة الحكم."""
    c = _w(claim)
    if not c:
        return {"ok": False, "verdict": "محتاج المعلومة"}
    if not has_date:
        return {"ok": True, "dated": False,
                "verdict": "المعلومة بلا تاريخ — وممكن تكون اتغيرت، يتقال ده في الرد"}
    return {"ok": True, "dated": True, "verdict": "المعلومة بتاريخها"}


def snippet_insufficient(snippets) -> dict:
    """٢٣٦٨: مقتطف واحد مش كافي للترجيح بين رأيين."""
    ss = _lst(snippets)
    if not ss:
        return {"ok": False, "verdict": "مفيش مقتطفات"}
    if len(ss) < 2:
        return {"ok": True, "sufficient": False,
                "verdict": "مقتطف واحد بس — ما نرجّحش بين رأيين بيه"}
    return {"ok": True, "sufficient": True, "verdict": f"{len(ss)} مقتطفات — الترجيح ممكن"}


def uncertainty_framing() -> dict:
    """٢٣٦٩: «غير مؤكد» قيمة علمية مش ضعف."""
    return {"ok": True,
            "message": "«مش متأكد» معناها إن فيه حاجة محتاجة تحقق، وده أأمن من تخمين واثق",
            "verdict": "صياغة عدم اليقين كقيمة"}


def limits_close(checked, unchecked) -> dict:
    """٢٣٧٢: إغلاق الرد بحدود ما تم التحقق منه."""
    ck = _lst(checked)
    un = _lst(unchecked)
    if not ck and not un:
        return {"ok": False, "verdict": "محتاج ما تم فحصه وما لم يتم"}
    return {"ok": True, "checked": ck, "unchecked": un,
            "verdict": f"اتحقق من {len(ck)} وباقي {len(un)} محتاج تحقق"}


def biological_number(value: float, low: float, high: float) -> dict:
    """٢٣٨٤: رقم بيولوجي أو تشريحي أو إحصائي في نطاق معقول."""
    try:
        v, l, h = float(value), float(low), float(high)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if l >= h:
        return {"ok": False, "verdict": "النطاق غير صالح"}
    return {"ok": l <= v <= h, "value": v, "range": [l, h],
            "verdict": (f"{v} داخل النطاق المعقول" if l <= v <= h
                        else f"{v} بره النطاق المعقول ({l}–{h}) — الرقم مشكوك فيه")}


def percentage_check(part: float, whole: float, claimed_percent: float) -> dict:
    """٢٣٨٧: دقة النسب المئوية والكسور."""
    try:
        p, w_, c = float(part), float(whole), float(claimed_percent)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "القيم مطلوبة"}
    if w_ == 0:
        return {"ok": False, "verdict": "المقام صفر — النسبة غير معرّفة"}
    actual = round(p / w_ * 100, 2)
    return {"ok": abs(actual - c) <= 0.5, "actual": actual, "claimed": c,
            "verdict": (f"النسبة الصحيحة {actual}% والنص قال {c}%" if abs(actual - c) > 0.5
                        else f"النسبة {actual}% مطابقة")}


def common_error_check(topic: str, known_errors=()) -> dict:
    """٢٤٠٨: خطأ شائع مرتبط بالمعلومة."""
    t = _w(topic)
    ke = _lst(known_errors)
    if not t:
        return {"ok": False, "verdict": "محتاج الموضوع"}
    if not ke:
        return {"ok": True, "errors": [], "verdict": "مفيش أخطاء شائعة مسجلة عن الموضوع"}
    return {"ok": True, "errors": ke,
            "verdict": f"فيه {len(ke)} خطأ شائع عن «{t}» — ينبّه عليه"}


def confidence_split(items) -> dict:
    """٢٤١٢: معلومة مؤكدة مقابل معلومة قيد التحقق."""
    rows = [r for r in (items or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر"}
    confirmed = [_w(r.get("text")) for r in rows if r.get("confirmed")]
    pending = [_w(r.get("text")) for r in rows if not r.get("confirmed")]
    return {"ok": True, "confirmed": confirmed, "pending": pending,
            "verdict": f"{len(confirmed)} مؤكدة و{len(pending)} قيد التحقق"}


def variable_relation(relation: str, stated: bool) -> dict:
    """٢٤١٤: العلاقة بين المتغيرات (طردية/عكسية/ثابتة)."""
    r = _w(relation)
    if r not in ("طردية", "عكسية", "ثابتة"):
        return {"ok": False, "kinds": ["طردية", "عكسية", "ثابتة"], "verdict": "نوع علاقة غير معروف"}
    if not stated:
        return {"ok": False, "verdict": "المصدر مش بيوضّح العلاقة — ما نستنتجهاش"}
    return {"ok": True, "relation": r, "verdict": f"العلاقة {r} منصوصة"}


def single_experience(evidence_kind: str) -> dict:
    """٢٤١٦: معلومة طبية مبنية على تجربة فردية."""
    k = _w(evidence_kind)
    if k in ("تجربة شخصية", "رأي"):
        return {"ok": False, "warning": True,
                "verdict": "تجربة فردية مش دليل طبي — يتقال ده صريح للطالب"}
    return {"ok": True, "evidence": k, "verdict": f"نوع الدليل: {k}"}
