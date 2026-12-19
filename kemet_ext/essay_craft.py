"""صنعة المقال والتعبير (chatgpt 18، ٤٥ بندًا): تحويل المشكلة لقضية، بنك أفكار غير مكرر،
مقارنة مفهومين، التدرج عام↔خاص، أولويات الحلول، فقرة التحديات، افتتاحيات وخواتيم متعددة
الأشكال، ترتيب الأفكار ودرجات الأهمية، جودة الملخص وترتيبه، الشواهد، التوازن، واختبارات
حذف الفقرة وتبديل ترتيبها.

مكمّل لـ`essay_structure` (الافتتاحية السياقية، جملة الانتقال، أدوات الربط) — البنود
المتداخلة مسجّلة هناك في STATUS مش مكررة هنا.
"""
from __future__ import annotations

import re


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _lst(v) -> list:
    return [_w(x) for x in (v or []) if _w(x)]


def problem_to_issue(problem: str, issue: str = "") -> dict:
    """٢٤٠٨: تحويل المشكلة لقضية قابلة للمناقشة."""
    p = _w(problem)
    if not p:
        return {"ok": False, "verdict": "محتاج وصف المشكلة"}
    i = _w(issue)
    if not i:
        return {"ok": False, "verdict": f"«{p}» وصف مشكلة — محتاج القضية: إيه اللي نتناقش فيه بالظبط؟"}
    return {"ok": True, "problem": p, "issue": i, "verdict": f"القضية: {i}"}


def ideas_bank(used_ideas, new_ideas) -> dict:
    """٢٤٠٩: بنك أفكار غير مكررة — ما تعتمدش على نفس الأفكار الجاهزة."""
    used = {_w(x) for x in (used_ideas or []) if _w(x)}
    new = _lst(new_ideas)
    if not new:
        return {"ok": False, "verdict": "مفيش أفكار جديدة مطروحة"}
    fresh = [x for x in new if x not in used]
    repeat = [x for x in new if x in used]
    return {"ok": bool(fresh), "fresh": fresh, "repeat": repeat,
            "verdict": (f"{len(fresh)} فكرة جديدة و{len(repeat)} مكررة" if fresh
                        else f"كل الأفكار ({len(repeat)}) مستخدمة قبل كده — محتاج زاوية جديدة")}


def opposing_concepts(first: str, second: str, addressed_both: bool) -> dict:
    """٢٤١٢: موضوع فيه مفهومان متقابلان."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج المفهومين"}
    return {"ok": True, "pass": bool(addressed_both), "concepts": [a, b],
            "verdict": (f"اتناول {a} و{b}" if addressed_both
                        else f"المقال بيتكلم عن واحد بس — لازم يوازن بين {a} و{b}")}


def general_to_specific(general_idea: str, example: str, order_ok: bool) -> dict:
    """٢٤١٣: من العام للخاص — الفكرة العامة قبل المثال."""
    g, e = _w(general_idea), _w(example)
    if not g or not e:
        return {"ok": False, "verdict": "محتاج الفكرة والمثال"}
    return {"ok": True, "pass": bool(order_ok),
            "verdict": ("الفكرة العامة قبل المثال — ترتيب سليم" if order_ok
                        else f"المثال «{e}» جه قبل توضيح الفكرة «{g}» — اقلبهم")}


def specific_to_general(details, conclusion: str = "") -> dict:
    """٢٤١٤: من الخاص للعام — استخلاص الدلالة العامة."""
    ds = _lst(details)
    if not ds:
        return {"ok": False, "verdict": "محتاج التفاصيل"}
    c = _w(conclusion)
    if not c:
        return {"ok": False, "verdict": "في تفاصيل بلا استخلاص — إيه الدلالة العامة؟"}
    return {"ok": True, "details": ds, "general": c, "verdict": f"الدلالة العامة: {c}"}


def solutions_priority(solutions) -> dict:
    """٢٤١٦: ترتيب الحلول حسب الأولوية."""
    rows = [r for r in (solutions or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش حلول مطروحة"}
    ranked = sorted(rows, key=lambda r: float(r.get("impact") or 0), reverse=True)
    missing = [i + 1 for i, r in enumerate(rows) if r.get("impact") in (None, "")]
    return {"ok": not missing, "order": [_w(r.get("solution")) for r in ranked], "missing": missing,
            "verdict": (f"البداية: {_w(ranked[0].get('solution'))}" if not missing
                        else f"{len(missing)} حل بلا تقدير أثر — الترتيب مش مبني على حاجة")}


def challenges_paragraph(benefits, challenges) -> dict:
    """٢٤١٧: فقرة التحديات — ما تتكلمش عن الفوائد بس."""
    bs = _lst(benefits)
    cs = _lst(challenges)
    if not bs:
        return {"ok": False, "verdict": "مفيش فوائد مطروحة"}
    if not cs:
        return {"ok": False, "verdict": "المقال بيتكلم عن الفوائد بس — ناقص فقرة التحديات"}
    return {"ok": True, "benefits": len(bs), "challenges": len(cs),
            "verdict": f"{len(bs)} فائدة و{len(cs)} تحدٍّ — متوازن"}


def intellectual_opening(question: str, opening: str = "") -> dict:
    """٢٤٢٤: افتتاح مقال يناقش قضية فكرية."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج سؤال القضية"}
    o = _w(opening)
    if not o:
        return {"ok": False, "starters": ["السؤال اللي بيطرح نفسه: " + q,
                                          "قبل ما نحكم، لازم نسأل: " + q],
                "verdict": "محتاج جملة افتتاحية تبدأ بالسؤال مش بتعريف"}
    return {"ok": True, "opening": o, "verdict": "افتتاحية فكرية جاهزة"}


def conclusion_recommendation(conclusion: str, recommendation: str = "") -> dict:
    """٢٤٢٨: خاتمة توصية — موقف عملي مش كلام عن الأهمية."""
    c, r = _w(conclusion), _w(recommendation)
    if not c:
        return {"ok": False, "verdict": "محتاج الخاتمة"}
    if not r:
        return {"ok": False, "verdict": "الخاتمة بتتكلم عن الأهمية بس — ناقص توصية عملية"}
    return {"ok": True, "recommendation": r, "verdict": f"توصية عملية: {r}"}


def bounded_open_conclusion(closing: str, main_topic: str, opens_new: bool = False) -> dict:
    """٢٤٣٠: خاتمة مفتوحة منضبطة — تفتح أفق متصل بالموضوع."""
    c, t = _w(closing), _w(main_topic)
    if not c or not t:
        return {"ok": False, "verdict": "محتاج الخاتمة والموضوع"}
    if opens_new:
        return {"ok": False, "verdict": "الخاتمة فتحت موضوع جديد — ترجع للموضوع الأساسي"}
    return {"ok": True, "closing": c, "verdict": "خاتمة مفتوحة متصلة بالموضوع"}


def one_sentence_conclusion(closing: str, max_words: int = 30) -> dict:
    """٢٤٣٤: خاتمة جملة واحدة بلا فقدان الرسالة."""
    c = _w(closing)
    if not c:
        return {"ok": False, "verdict": "محتاج الخاتمة"}
    try:
        m = int(max_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الكلمات لازم رقم"}
    n = len(c.split())
    return {"ok": n <= m, "words": n, "closing": c,
            "verdict": (f"خاتمة في {n} كلمة — مركزة" if n <= m
                        else f"{n} كلمة — أطول من {m}، اختصرها لجملة واحدة")}


def gradual_progression(step_small: str, step_big: str, bridge: str = "") -> dict:
    """٢٤٣٩: التدرج بين الأفكار — تمهيد قبل النتيجة الكبيرة."""
    a, b = _w(step_small), _w(step_big)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الفكرتين"}
    br = _w(bridge)
    if not br:
        return {"ok": False, "verdict": "قفزة من فكرة بسيطة لنتيجة كبيرة بلا تمهيد — ناقص جملة تدرج"}
    return {"ok": True, "bridge": br, "verdict": f"التدرج: {a} → {br} → {b}"}


def explanatory_paragraph(concept: str, how: str = "", why: str = "") -> dict:
    """٢٤٤١: فقرة تفسيرية — كيف يعمل ولماذا يحدث."""
    c = _w(concept)
    if not c:
        return {"ok": False, "verdict": "محتاج المفهوم"}
    missing = [n for n, v in (("كيف يعمل", _w(how)), ("لماذا يحدث", _w(why))) if not v]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": f"«{c}» مذكور بلا تفسير — ناقص: {'، '.join(missing)}"}
    return {"ok": True, "concept": c, "how": _w(how), "why": _w(why),
            "verdict": "فقرة تفسيرية كاملة"}


def split_layers(paragraph: str, layers) -> dict:
    """٢٤٤٣: فقرة متعددة الطبقات — تعريف ورأي ومثال ونتيجة في جملة واحدة."""
    p = _w(paragraph)
    ls = _lst(layers)
    if not p:
        return {"ok": False, "verdict": "محتاج الفقرة"}
    if len(ls) < 2:
        return {"ok": False, "verdict": "محتاج طبقات الفقرة (تعريف/رأي/مثال/نتيجة)"}
    sentences = [s.strip() for s in re.split(r"[.؟!]", p) if s.strip()]
    if len(ls) > 1 and len(sentences) == 1:
        return {"ok": False, "layers": ls,
                "verdict": f"{len(ls)} طبقات في جملة واحدة — اقسمها لجمل منفصلة"}
    return {"ok": True, "layers": ls, "sentences": len(sentences),
            "verdict": f"{len(ls)} طبقات في {len(sentences)} جملة"}


def time_transition_check(sequence) -> dict:
    """٢٤٤٥: الانتقال الزمني المربك بين الماضي والحاضر والمستقبل."""
    seq = [_w(x) for x in (sequence or []) if _w(x)]
    if len(seq) < 2:
        return {"ok": False, "verdict": "محتاج ترتيبًا زمنيًا"}
    allowed = ("ماضي", "حاضر", "مستقبل")
    bad = [s for s in seq if s not in allowed]
    if bad:
        return {"ok": False, "verdict": f"أزمنة غير معروفة: {'، '.join(bad)}"}
    jumps = [i for i in range(len(seq) - 1)
             if allowed.index(seq[i + 1]) - allowed.index(seq[i]) > 1]
    return {"ok": not jumps, "sequence": seq, "jumps": jumps,
            "verdict": (f"{len(jumps)} قفزة زمنية بلا تمهيد" if jumps
                        else "الانتقال الزمني مرتب")}


def contrast_connector_check(first: str, second: str, connector: str = "لكن") -> dict:
    """٢٤٤٦: أداة استدراك بلا اختلاف منطقي."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الجملتين"}
    if a == b:
        return {"ok": False, "verdict": f"«{connector}» بين جملتين متطابقتين — مفيش اختلاف"}
    return {"ok": True, "connector": connector, "verdict": "الاستدراك له اختلاف فعلي"}


def reason_connector_check(claim: str, reason: str) -> dict:
    """٢٤٤٧: جملة تعليل مش بتفسر اللي قبلها."""
    c, r = _w(claim), _w(reason)
    if not c or not r:
        return {"ok": False, "verdict": "محتاج الفكرة والتعليل"}
    shared = any(w in r for w in c.split() if len(w) > 3)
    return {"ok": shared, "claim": c, "reason": r,
            "verdict": ("التعليل بيرجع للفكرة" if shared
                        else "التعليل مش مرتبط بالفكرة — إما يتغير أو يتشال")}


def inference_connector_check(premise: str, conclusion: str) -> dict:
    """٢٤٤٨: «لذلك» بلا نتيجة مستخلصة فعلًا."""
    p, c = _w(premise), _w(conclusion)
    if not p or not c:
        return {"ok": False, "verdict": "محتاج المقدمة والنتيجة"}
    if p == c:
        return {"ok": False, "verdict": "«لذلك» بتكرر المقدمة — مفيش استخلاص"}
    return {"ok": True, "verdict": "فيه نتيجة مستخلصة بعد «لذلك»"}


def example_after_idea(idea: str, example: str, order_ok: bool) -> dict:
    """٢٤٥٠: ترتيب المثال والتفسير."""
    i, e = _w(idea), _w(example)
    if not i or not e:
        return {"ok": False, "verdict": "محتاج الفكرة والمثال"}
    return {"ok": True, "pass": bool(order_ok),
            "verdict": ("الفكرة قبل المثال" if order_ok
                        else "المثال جه قبل الفكرة — القارئ مش عارف بيمثل إيه")}


def importance_levels(ideas) -> dict:
    """٢٤٥٢: درجات الأهمية — المهم والهامشي مش على نفس المستوى."""
    rows = [r for r in (ideas or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش أفكار"}
    levels = {_w(r.get("level")) for r in rows}
    if len(levels) < 2:
        return {"ok": False, "verdict": "كل الأفكار على نفس المستوى — محتاج تفريق أهم/هامشي"}
    return {"ok": True, "levels": sorted(levels),
            "verdict": f"{len(levels)} مستويات أهمية"}


def discourse_levels(paragraph: str, levels) -> dict:
    """٢٤٥٣: الخلط بين الخطاب العام والحديث المباشر والتأمل الشخصي."""
    p = _w(paragraph)
    ls = _lst(levels)
    if not p or not ls:
        return {"ok": False, "verdict": "محتاج الفقرة ومستويات الخطاب"}
    if len(set(ls)) > 1:
        return {"ok": False, "levels": ls,
                "verdict": "الفقرة بتخلط أكتر من مستوى خطاب بلا تمهيد — اختار مستوى واحد"}
    return {"ok": True, "level": ls[0], "verdict": f"مستوى خطاب واحد: {ls[0]}"}


def summary_order(original_order, summary_order_list) -> dict:
    """٢٤٥٩: ترتيب الملخص بحسب النص الأصلي."""
    o = _lst(original_order)
    s = _lst(summary_order_list)
    if not o or not s:
        return {"ok": False, "verdict": "محتاج ترتيب النص وترتيب الملخص"}
    common = [x for x in o if x in s]
    ok = common == [x for x in s if x in o]
    return {"ok": ok, "order": common,
            "verdict": ("الملخص بنفس مسار النص" if ok
                        else "الملخص غيّر مسار النص — رتّبه زي الأصل")}


def explanatory_summary(summary: str, relations=()) -> dict:
    """٢٤٦٣: ملخص النص التفسيري — العلاقات اللي بتفسر الظاهرة."""
    s = _w(summary)
    rs = _lst(relations)
    if not s:
        return {"ok": False, "verdict": "محتاج الملخص"}
    if not rs:
        return {"ok": False, "verdict": "الملخص بيختصر الشرح وحذف العلاقات — ناقص التفسير"}
    missing = [r for r in rs if r not in s]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"{len(missing)} علاقة تفسيرية ضاعت في الملخص" if missing
                        else "الملخص حافظ على العلاقات")}


def narrative_summary(summary: str, pivotal_event: str) -> dict:
    """٢٤٦٤: ملخص النص السردي — الحدث المحوري."""
    s, p = _w(summary), _w(pivotal_event)
    if not s or not p:
        return {"ok": False, "verdict": "محتاج الملخص والحدث المحوري"}
    return {"ok": p in s, "pivotal": p,
            "verdict": ("الحدث المحوري موجود" if p in s
                        else f"الملخص حفظ تفاصيل وحذف الحدث المحوري «{p}»")}


def copied_sentence(summary_sentence: str, original_sentence: str) -> dict:
    """٢٤٦٦: جملة منسوخة في الملخص بدل إعادة صياغة."""
    a, b = _w(summary_sentence), _w(original_sentence)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الجملتين"}
    if a == b:
        return {"ok": False, "copied": True, "verdict": "الجملة منسوخة حرفيًا — أعد صياغتها"}
    shared = len(set(a.split()) & set(b.split())) / max(len(set(b.split())), 1)
    return {"ok": True, "copied": shared > 0.8, "overlap": round(shared, 2),
            "verdict": (f"تشابه {round(shared * 100)}% — قريب من النسخ" if shared > 0.8
                        else "إعادة صياغة فعلية")}


def summary_title(title: str, summary: str) -> dict:
    """٢٤٦٨: عنوان الملخص يمثل النص."""
    t, s = _w(title), _w(summary)
    if not t or not s:
        return {"ok": False, "verdict": "محتاج العنوان والملخص"}
    shared = [w for w in t.split() if len(w) > 3 and w in s]
    return {"ok": bool(shared), "shared": shared,
            "verdict": ("العنوان متصل بالملخص" if shared
                        else "العنوان مش من الملخص — راجع الفكرة الأساسية")}


def governing_idea(candidate: str, is_detail: bool, main: str = "") -> dict:
    """٢٤٧٢: الفكرة الحاكمة مش جملة تفصيلية جذابة."""
    c = _w(candidate)
    if not c:
        return {"ok": False, "verdict": "محتاج الفكرة المرشحة"}
    if is_detail:
        return {"ok": False, "verdict": f"«{c}» تفصيلية مش فكرة حاكمة — الفكرة لازم تشمل المقال"}
    m = _w(main)
    return {"ok": True, "idea": c, "main": m or c, "verdict": f"الفكرة الحاكمة: {m or c}"}


def oral_summary_check(summary: str, spoken_explanation: str = "") -> dict:
    """٢٤٧٤: استرجاع الملخص شفهيًا — هل بيعكس فهم الطالب؟"""
    s = _w(summary)
    if not s:
        return {"ok": False, "verdict": "محتاج الملخص"}
    e = _w(spoken_explanation)
    if not e:
        return {"ok": False, "verdict": "محتاج شرح شفهي — الملخص المكتوب لوحده مش دليل فهم"}
    return {"ok": True, "spoken": e, "verdict": "الملخص اتشرح شفهيًا"}


def decorative_language(essay: str, decorated_phrases) -> dict:
    """٢٥٠٥: الزخرفة اللغوية اللي بتطوّل الجملة وتقلل وضوحها."""
    e = _w(essay)
    ps = _lst(decorated_phrases)
    if not e:
        return {"ok": False, "verdict": "محتاج النص"}
    hit = [p for p in ps if p in e]
    return {"ok": not hit, "hit": hit,
            "verdict": (f"{len(hit)} تعبير مزخرف يطول الجملة بلا معنى" if hit
                        else "الأسلوب بلا زخرفة زايدة")}


def style_topic_fit(style: str, topic_kind: str, emotional: bool = False) -> dict:
    """٢٥٠٧: تناسب الأسلوب مع الموضوع."""
    s, t = _w(style), _w(topic_kind)
    if not s or not t:
        return {"ok": False, "verdict": "محتاج الأسلوب ونوع الموضوع"}
    if t in ("علمي", "تحليلي") and emotional:
        return {"ok": False, "verdict": f"موضوع {t} بلسان عاطفي — محتاج أسلوب تحليلي"}
    return {"ok": True, "style": s, "topic": t, "verdict": f"أسلوب {s} مناسب لموضوع {t}"}


def exam_example_quality(example: str, idea: str, relevant: bool = True) -> dict:
    """٢٥١٠: جودة المثال الامتحاني."""
    e, i = _w(example), _w(idea)
    if not e or not i:
        return {"ok": False, "verdict": "محتاج المثال والفكرة"}
    return {"ok": relevant, "example": e,
            "verdict": ("المثال يخدم الفكرة" if relevant
                        else "المثال بعيد عن الفكرة — يتغير لمثال مناسب")}


def length_fit(words: int, required_words: int, tolerance: float = 0.25) -> dict:
    """٢٥١٢: تناسب الطول مع المطلوب."""
    try:
        w, r = int(words), int(required_words)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if w < 0 or r < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    ok = r * (1 - tolerance) <= w <= r * (1 + tolerance)
    return {"ok": ok, "words": w, "required": r,
            "verdict": (f"{w} كلمة لمطلوب {r} — مناسب" if ok
                        else f"{w} كلمة لمطلوب {r} — {'طويل' if w > r else 'قصير'}")}


def style_independence(essay: str, template_phrases) -> dict:
    """٢٥١٣: استقلال أسلوب الطالب عن القوالب الجاهزة."""
    e = _w(essay)
    ps = _lst(template_phrases)
    if not e:
        return {"ok": False, "verdict": "محتاج النص"}
    hit = [p for p in ps if p in e]
    return {"ok": not hit, "templates": hit,
            "verdict": (f"{len(hit)} عبارة قالب جاهز — يقلل الأسلوب الشخصي" if hit
                        else "الأسلوب مستقل عن القوالب")}


def religious_occasion(occasion: str, body: str, school_tone: bool) -> dict:
    """٢٥١٦: التعبير في المناسبات الدينية بلغة مدرسية مناسبة."""
    o, b = _w(occasion), _w(body)
    if not o or not b:
        return {"ok": False, "verdict": "محتاج المناسبة والنص"}
    return {"ok": True, "pass": bool(school_tone), "occasion": o,
            "verdict": ("لغة مدرسية مناسبة للمناسبة" if school_tone
                        else "الأسلوب مش مناسب للمناسبة — يحتاج ضبط لغوي")}


def purpose_distinction(topic_a: str, purpose_a: str, topic_b: str, purpose_b: str) -> dict:
    """٢٥١٩: تمييز مقاصد الموضوعات المتشابهة (العلم/العمل/الاجتهاد)."""
    ta, pa = _w(topic_a), _w(purpose_a)
    tb, pb = _w(topic_b), _w(purpose_b)
    if not all((ta, pa, tb, pb)):
        return {"ok": False, "verdict": "محتاج الموضوعين ومقصد كل واحد"}
    return {"ok": pa != pb, "purposes": {ta: pa, tb: pb},
            "verdict": ("المقاصد متمايزة" if pa != pb
                        else f"نفس المقصد لموضوعين ({ta} و{tb}) — لازم تمييز")}


def homeland_responsibility(general_phrases: int, individual_roles) -> dict:
    """٢٥٢٠: الوطن والمجتمع — مسؤولية الفرد مش عبارات عامة."""
    try:
        n = int(general_phrases)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد العبارات لازم رقم"}
    rs = _lst(individual_roles)
    if n < 0:
        return {"ok": False, "verdict": "قيمة غير صالحة"}
    if not rs:
        return {"ok": False, "verdict": f"{n} عبارة عامة بلا مسؤولية فردية — ضيف أدوارًا محددة"}
    return {"ok": True, "roles": rs, "verdict": f"{len(rs)} دور فردي محدد"}


def environment_essay(causes, solutions) -> dict:
    """٢٥٢١: مقال البيئة — أسباب وحلول مش أضرار بس."""
    cs = _lst(causes)
    ss = _lst(solutions)
    missing = [n for n, v in (("الأسباب", cs), ("الحلول", ss)) if not v]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": f"مقال البيئة ناقصه: {'، '.join(missing)}"}
    return {"ok": True, "causes": len(cs), "solutions": len(ss), "verdict": "أسباب وحلول موجودة"}


def technology_both_sides(benefits, harms) -> dict:
    """٢٥٢٢: مقال التكنولوجيا — الجانبين."""
    b = _lst(benefits)
    h = _lst(harms)
    missing = [n for n, v in (("المزايا", b), ("الأضرار", h)) if not v]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": f"المقال واقف على جانب واحد — ناقص: {'، '.join(missing)}"}
    return {"ok": True, "benefits": len(b), "harms": len(h), "verdict": "الجانبين متناولين"}


def youth_roles(roles, challenges) -> dict:
    """٢٥٢٣: مقال الشباب — أدوار وتحديات محددة."""
    rs = _lst(roles)
    cs = _lst(challenges)
    missing = [n for n, v in (("الأدوار", rs), ("التحديات", cs)) if not v]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": f"عبارات عامة عن الشباب — ناقص: {'، '.join(missing)}"}
    return {"ok": True, "roles": len(rs), "challenges": len(cs), "verdict": "أدوار وتحديات محددة"}


def arabic_language_preservation(importance: str, manifestations=()) -> dict:
    """٢٥٢٤: اللغة العربية — مظاهر المحافظة عليها."""
    i = _w(importance)
    ms = _lst(manifestations)
    if not i:
        return {"ok": False, "verdict": "محتاج الحديث عن الأهمية"}
    if not ms:
        return {"ok": False, "verdict": "كلام عن الأهمية بلا مظاهر عملية للمحافظة"}
    return {"ok": True, "manifestations": ms, "verdict": f"{len(ms)} مظهر للمحافظة"}


def witness_position(paragraph: str, witness: str, explained: bool) -> dict:
    """٢٥٢٦: موضع الشاهد في الفقرة وعلاقته بالفكرة."""
    p, w = _w(paragraph), _w(witness)
    if not p or not w:
        return {"ok": False, "verdict": "محتاج الفقرة والشاهد"}
    if w not in p:
        return {"ok": False, "verdict": "الشاهد مش موجود في الفقرة"}
    if not explained:
        return {"ok": False, "verdict": "الشاهد موجود بلا تفسير علاقته بالفكرة"}
    return {"ok": True, "witness": w, "verdict": "الشاهد مفسّر في الفقرة"}


def witness_to_application(witness: str, application: str = "") -> dict:
    """٢٥٢٧: من الشاهد للتطبيق في الواقع."""
    w = _w(witness)
    if not w:
        return {"ok": False, "verdict": "محتاج الشاهد"}
    a = _w(application)
    if not a:
        return {"ok": False, "verdict": "الشاهد مذكور بلا أثر في الواقع — ضيف التطبيق"}
    return {"ok": True, "witness": w, "application": a, "verdict": "الشاهد متبوع بتطبيق"}


def citation_overload(citations: int, total_sentences: int, limit: float = 0.4) -> dict:
    """٢٥٢٨: الإفراط في الشواهد على حساب الشرح."""
    try:
        c, t = int(citations), int(total_sentences)
        l = float(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if t < 1 or c < 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    share = c / t
    return {"ok": share <= l, "share": round(share, 2),
            "verdict": (f"{round(share * 100)}% من الجمل شواهد — إفراط، زوّد شرحك"
                        if share > l else f"{round(share * 100)}% شواهد — متوازن")}


def witness_context(witness: str, preceding_sentence: str = "") -> dict:
    """٢٥٢٩: دمج الشاهد في السياق بتمهيد قبله."""
    w = _w(witness)
    if not w:
        return {"ok": False, "verdict": "محتاج الشاهد"}
    p = _w(preceding_sentence)
    if not p:
        return {"ok": False, "verdict": "الشاهد جه بلا تمهيد — يبقى مدخل غريب"}
    return {"ok": True, "lead_in": p, "verdict": "للشاهد تمهيد قبله"}


def balanced_essay(supporting, objections) -> dict:
    """٢٥٣١: المقال المتوازن — الاعتراضات المهمة."""
    s = _lst(supporting)
    o = _lst(objections)
    if not s:
        return {"ok": False, "verdict": "مفيش جانب مؤيد"}
    if not o:
        return {"ok": False, "verdict": "المقال بيعرض الجانب المؤيد بس — ناقص الاعتراضات"}
    return {"ok": True, "supporting": len(s), "objections": len(o), "verdict": "مقال متوازن"}


def paragraph_deletion_test(paragraph: str, main_idea: str, contributes: bool) -> dict:
    """٢٥٣٨: اختبار حذف الفقرة وتأثيرها."""
    p, m = _w(paragraph), _w(main_idea)
    if not p or not m:
        return {"ok": False, "verdict": "محتاج الفقرة والفكرة الأساسية"}
    return {"ok": True, "necessary": bool(contributes),
            "verdict": ("الفقرة ضرورية" if contributes
                        else "لو حذفتها المعنى ما ينقصش — تتشال أو تتدمج")}


def paragraph_order_test(order, better_order, clearer: bool) -> dict:
    """٢٥٣٩: اختبار تبديل ترتيب الفقرات."""
    a = _lst(order)
    b = _lst(better_order)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الترتيبين"}
    return {"ok": True, "switch": bool(clearer), "suggested": b,
            "verdict": ("الترتيب البديل أوضح — اتبعه" if clearer
                        else "الترتيب الحالي أوضح من البديل")}


def first_last_impression(first_paragraph: str, last_paragraph: str) -> dict:
    """٢٥٤٣: أول وآخر انطباع للمقال."""
    f, l = _w(first_paragraph), _w(last_paragraph)
    if not f or not l:
        return {"ok": False, "verdict": "محتاج أول فقرة وآخر فقرة"}
    same_opening = f[:40] == l[:40]
    return {"ok": not same_opening, "opening": f[:60], "closing": l[:60],
            "verdict": ("آخر فقرة بتكرر أول فقرة — غيّر الخاتمة" if same_opening
                        else "الانطباع الأول والآخر مختلفين")}
