"""بناء موضوع التعبير: الفكرة الخام إلى أطروحة، زوايا المعالجة، مخطط الفقرات، صلاحية الفكرة، أسئلة تبني
المقال، تنوع الفقرات، محاور العنوان، حدود الموضوع، البدايات السياقية، ملاءمة المقدمة، الجملة الافتتاحية
المستهلكة، خاتمة النتيجة، تكرار المقدمة في الخاتمة، اكتمال المقدمة والخاتمة، المقدمة المنفصلة، الفقرة
اليتيمة، الجملة الانتقالية، وخريطة الإحالة بين الأفكار.

بنود دفعة ١٨ chatgpt (high): ٢٣٩٥–٢٤٣٧.
"""
from __future__ import annotations

import re

ANGLE_KINDS = ("اجتماعية", "علمية", "أخلاقية", "إنسانية")

IDEA_LINKS = ("مرتبطة مباشرة", "مساندة", "خارجة عن الموضوع")

PART_FUNCTIONS = ("مقدمة", "عرض", "خاتمة")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _int(value, label: str, minimum: int = 0) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if n < minimum:
        raise ValueError(f"{label} غير صالح")
    return n


def raw_idea_to_thesis(raw_idea: str) -> dict:
    """٢٣٩٥: جملة عفوية واحدة، ثم قضية مركزية وموقف واضح للموافقة قبل الكتابة."""
    r = _w(raw_idea)
    if not r:
        return {"ok": False, "reason": "التحويل يحتاج فكرة مكتوبة"}
    if len(r.split()) < 3:
        return {"ok": False, "reason": "الفكرة أقصر من أن تُستخرج منها قضية"}
    return {"ok": True, "raw": r, "central_claim": None, "stance": None,
            "ask_approval_before_writing": True}


def topic_angles(title: str, kinds=None) -> dict:
    """٢٣٩٦: زوايا اجتماعية وعلمية وأخلاقية وإنسانية، واختيار زاويتين وبيان اختلاف الرسالة."""
    t = _w(title)
    if not t:
        return {"ok": False, "reason": "المولد يحتاج عنوانًا"}
    ks = [_w(k) for k in (kinds or ANGLE_KINDS) if _w(k)]
    bad = [k for k in ks if k not in ANGLE_KINDS]
    if bad:
        return {"ok": False, "reason": "زاوية غير معروفة", "unknown": bad,
                "known": list(ANGLE_KINDS)}
    if len(ks) < 2:
        return {"ok": False, "reason": "الاختيار يحتاج زاويتين"}
    return {"ok": True, "title": t, "angles": ks, "choose_two": True,
            "explain_message_difference": True}


def paragraph_plan(title: str, parts) -> dict:
    """٢٣٩٧: وظيفة المقدمة وكل فقرة والخاتمة، مع إمكانية إعادة الترتيب قبل الصياغة."""
    t = _w(title)
    if not t:
        return {"ok": False, "reason": "المخطط يحتاج عنوانًا"}
    rows = []
    for p in parts or []:
        if isinstance(p, dict):
            fn = _w(p.get("function"))
            role = _w(p.get("role"))
        else:
            fn, role = _w(p), ""
        if not fn:
            continue
        if fn not in PART_FUNCTIONS:
            return {"ok": False, "reason": "وظيفة فقرة غير معروفة", "known": list(PART_FUNCTIONS)}
        rows.append({"function": fn, "role": role or None})
    if not rows:
        return {"ok": False, "reason": "المخطط يحتاج فقرات"}
    if rows[0]["function"] != "مقدمة" or rows[-1]["function"] != "خاتمة":
        return {"ok": False, "reason": "المخطط يبدأ بمقدمة وينتهي بخاتمة"}
    return {"ok": True, "title": t, "plan": rows, "reorder_allowed": True,
            "draft_after_approval": True}


def idea_validity(idea: str, title: str, link: str = "") -> dict:
    """٢٣٩٨: الفكرة مقابل كلمات العنوان ومقصده، ثم تصنيفها مع السبب."""
    i, t = _w(idea), _w(title)
    if not i or not t:
        return {"ok": False, "reason": "الاختبار يحتاج فكرة وعنوانًا"}
    l = _w(link)
    if l and l not in IDEA_LINKS:
        return {"ok": False, "reason": "تصنيف غير معروف", "known": list(IDEA_LINKS)}
    words = [w for w in re.split(r"\s+", t) if len(w) > 2]
    shared = [w for w in words if w in i]
    if not l:
        guess = IDEA_LINKS[0] if shared else IDEA_LINKS[2]
        return {"ok": True, "shared_words": shared, "suggested": guess,
                "ask_student_verdict": True}
    return {"ok": True, "shared_words": shared, "verdict": l, "give_reason": True}


def building_questions(axes=None) -> dict:
    """٢٣٩٩: أسئلة استكشافية عن الأسباب والنتائج ومسؤولية الفرد والمجتمع."""
    source = ("أسباب", "نتائج", "مسؤولية الفرد", "مسؤولية المجتمع") if axes is None else axes
    ax = [_w(a) for a in source if _w(a)]
    if not ax:
        return {"ok": False, "reason": "المولد يحتاج محاور"}
    return {"ok": True, "axes": ax, "questions": len(ax),
            "turn_answers_into_ideas": True, "write_essay_for_student": False}


def paragraph_diversity(central_meanings) -> dict:
    """٢٤٠٠: المعنى المركزي لكل فقرة، والفقرات المتداخلة، واقتراح اختلاف حقيقي."""
    ms = [_w(m) for m in (central_meanings or []) if _w(m)]
    if len(ms) < 2:
        return {"ok": False, "reason": "المقياس يحتاج فقرتين على الأقل"}
    overlaps = []
    for i in range(len(ms)):
        for j in range(i + 1, len(ms)):
            if ms[i] == ms[j]:
                overlaps.append([i + 1, j + 1])
    return {"ok": True, "meanings": ms, "overlapping": overlaps,
            "distinct": not overlaps, "suggest_real_difference": bool(overlaps)}


def title_to_axes(title: str, axes) -> dict:
    """٢٤٠١: ثلاثة إلى خمسة محاور مرتبة من التعريف إلى الأثر العملي."""
    t = _w(title)
    if not t:
        return {"ok": False, "reason": "المحاور تحتاج عنوانًا"}
    ax = [_w(a) for a in (axes or []) if _w(a)]
    if not 3 <= len(ax) <= 5:
        return {"ok": False, "reason": "المحاور من ثلاثة إلى خمسة", "count": len(ax)}
    return {"ok": True, "title": t, "axes": ax,
            "order": ["التعريف", "الأبعاد العملية", "الأثر"]}


def topic_boundaries(title: str, inside, outside) -> dict:
    """٢٤١٨: ما يدخل في الموضوع وما يخرج عنه."""
    t = _w(title)
    ins = [_w(x) for x in (inside or []) if _w(x)]
    outs = [_w(x) for x in (outside or []) if _w(x)]
    if not t or not ins:
        return {"ok": False, "reason": "الحدود تحتاج عنوانًا وما يدخل فيه"}
    return {"ok": True, "title": t, "inside": ins, "outside": outs,
            "exclude": outs}


def contextual_opening(context: str, link_to_topic: str = "") -> dict:
    """٢٤٢٠: بداية سياقية ثم ربطها بالموضوع."""
    c = _w(context)
    if not c:
        return {"ok": False, "reason": "المولد يحتاج سياقًا"}
    return {"ok": True, "opening": c, "link": _w(link_to_topic) or None,
            "must_link_to_topic": True}


def intro_fits_title(intro: str, title: str) -> dict:
    """٢٤٢١: هل المقدمة تخدم العنوان أم تنحرف عنه."""
    i, t = _w(intro), _w(title)
    if not i or not t:
        return {"ok": False, "reason": "الفحص يحتاج مقدمة وعنوانًا"}
    words = [w for w in re.split(r"\s+", t) if len(w) > 2]
    shared = [w for w in words if w in i]
    return {"ok": True, "shared_words": shared, "fits": bool(shared),
            "explain_drift": not shared}


def cliched_opening(opening: str, cliches) -> dict:
    """٢٤٢٦: الجملة الافتتاحية المستهلكة، وبديل مباشر."""
    o = _w(opening)
    if not o:
        return {"ok": False, "reason": "المراجع يحتاج جملة افتتاحية"}
    cl = [_w(c) for c in (cliches or []) if _w(c)]
    if not cl:
        return {"ok": False, "reason": "المراجع يحتاج قائمة الجمل المستهلكة"}
    hits = [c for c in cl if c in o]
    return {"ok": True, "opening": o, "cliches": hits, "tired": bool(hits),
            "suggest_direct_alternative": bool(hits)}


def conclusion_of_result(claim: str, result: str = "") -> dict:
    """٢٤٢٧: خاتمة تبني على النتيجة لا تعيد المقدمة."""
    c = _w(claim)
    if not c:
        return {"ok": False, "reason": "المدرب يحتاج نتيجة الموضوع"}
    return {"ok": True, "claim": c, "result": _w(result) or None,
            "builds_on_result": True}


def intro_repeated_in_conclusion(intro: str, conclusion: str) -> dict:
    """٢٤٢٩: تكرار المقدمة في الخاتمة."""
    i, c = _w(intro), _w(conclusion)
    if not i or not c:
        return {"ok": False, "reason": "الفحص يحتاج مقدمة وخاتمة"}
    iw = [w for w in re.split(r"\s+", i) if len(w) > 3]
    repeated = [w for w in iw if w in c]
    ratio = round(len(repeated) / len(iw), 2) if iw else 0.0
    return {"ok": True, "repeated_words": repeated, "ratio": ratio,
            "repeats": ratio >= 0.5}


def completeness(part: str, kind: str, elements) -> dict:
    """٢٤٣١ و٢٤٣٢: عناصر المقدمة أو الخاتمة المطلوبة."""
    p = _w(part)
    if not p:
        return {"ok": False, "reason": "الاختبار يحتاج نص الجزء"}
    k = _w(kind)
    if k not in ("مقدمة", "خاتمة"):
        return {"ok": False, "reason": "الجزء يجب أن يكون مقدمة أو خاتمة"}
    els = [_w(e) for e in (elements or []) if _w(e)]
    if not els:
        return {"ok": False, "reason": "الاختبار يحتاج عناصر"}
    missing = [e for e in els if e not in p]
    return {"ok": True, "kind": k, "missing": missing, "complete": not missing}


def detached_intro(intro: str, body: str) -> dict:
    """٢٤٣٣: مقدمة منفصلة عن صلب الموضوع."""
    i, b = _w(intro), _w(body)
    if not i or not b:
        return {"ok": False, "reason": "الفحص يحتاج مقدمة وصلبًا"}
    iw = [w for w in re.split(r"\s+", i) if len(w) > 3]
    shared = [w for w in iw if w in b]
    return {"ok": True, "shared_words": shared, "detached": not shared,
            "bridge_needed": not shared}


def orphan_paragraph(paragraph: str, neighbours) -> dict:
    """٢٤٣٥: فقرة لا تتصل بما قبلها ولا بما بعدها."""
    p = _w(paragraph)
    if not p:
        return {"ok": False, "reason": "الفحص يحتاج فقرة"}
    ns = [_w(n) for n in (neighbours or []) if _w(n)]
    if not ns:
        return {"ok": False, "reason": "الفحص يحتاج فقرات مجاورة"}
    pw = [w for w in re.split(r"\s+", p) if len(w) > 3]
    linked = any(w in n for n in ns for w in pw)
    return {"ok": True, "linked": linked, "orphan": not linked,
            "suggest_link": not linked}


def transition_sentence(previous: str, next_idea: str, transition: str = "") -> dict:
    """٢٤٣٦: جملة انتقالية تربط الفقرتين."""
    a, b = _w(previous), _w(next_idea)
    if not a or not b:
        return {"ok": False, "reason": "الانتقال يحتاج فقرتين"}
    return {"ok": True, "from": a, "to": b, "transition": _w(transition) or None,
            "ask_student_writes": True}


def referral_map(paragraphs, references) -> dict:
    """٢٤٣٧: خريطة الإحالة بين الأفكار داخل المقال."""
    ps = [_w(p) for p in (paragraphs or []) if _w(p)]
    if len(ps) < 2:
        return {"ok": False, "reason": "الخريطة تحتاج فقرتين على الأقل"}
    try:
        n = _int(len(references or []), "الإحالات")
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    return {"ok": True, "paragraphs": len(ps), "references": n,
            "dangling": n > len(ps) - 1}
