"""سلسلة التحقق: صياغة النفي بنطاق البحث، عداد المصادر، تعذر الوصول، المصدر غير المباشر، منع
المرجع المولّد، قفل الإحالة غير المقروءة، المتاح مقابل المعاين، إعادة التوجيه، النصوص المنسوخة،
المصادر المتعارضة، نقص الدليل، قالب حدود التحقق، فحص الإجابة بلا مصدر، اتساق المرجع مع الادعاء،
تقرير التحقق، الادعاء المصطنع، وسجل سلسلة الإثبات.

بنود دفعة ١٣ chatgpt (high): ١٧٧٦–١٧٩٥.
"""
from __future__ import annotations

import re

READ_STATES = ("مقروء", "جزئي", "غير مقروء")

FAILURE_KINDS = ("حظر", "مهلة", "خطأ")

RULING_WORDS = ("يجوز", "لا يجوز", "واجب", "حرام", "حلال", "فتوى", "الحكم", "يجب", "يحرم")


def _tokens(text: str) -> list:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = re.sub(r"[^\u0621-\u064a\s]", " ", t)
    return [w for w in t.split() if w]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", " ".join(_tokens(text))).strip()


def absence_claim(sources: list) -> dict:
    """١٧٧٦: النفي مرتبط بنطاق المصادر التي رُوجعت فعلًا."""
    clean = [str(s).strip() for s in (sources or []) if str(s).strip()]
    if not clean:
        return {"ok": False, "reason": "لا نفي بلا نطاق مصادر مفحوصة"}
    return {"ok": True, "sources": clean,
            "text": "لم أعثر عليه في المصادر التي راجعتها: " + "، ".join(clean),
            "absolute_denial": False}


def search_scope(sources: list) -> dict:
    """١٧٧٧: المصادر المقروءة تُعد وتُسمى، فلا إيحاء ببحث شامل."""
    clean = [str(s).strip() for s in (sources or []) if str(s).strip()]
    return {"ok": True, "count": len(clean), "sources": clean,
            "claim_full_coverage": False}


def access_failure(kind: str, detail: str = "") -> dict:
    """١٧٧٨: الحظر أو المهلة أو الخطأ ليست صفحة خالية من المعلومة."""
    k = str(kind or "").strip()
    if not k:
        return {"ok": True, "status": "لا فشل", "treat_as_empty": False}
    if k not in FAILURE_KINDS:
        return {"ok": False, "reason": "نوع فشل غير معروف", "kind": k}
    return {"ok": True, "status": "تعذر الوصول", "kind": k,
            "detail": str(detail or "").strip() or None, "treat_as_empty": False}


def indirect_source(original_read: bool) -> dict:
    """١٧٧٩: الصفحة الناقلة ليست المرجع الأصلي ما لم يُقرأ الأصل."""
    if original_read:
        return {"ok": True, "kind": "مصدر أصلي", "secondary": False}
    return {"ok": True, "kind": "نقل ثانوي", "secondary": True}


def reference_gate(reference: str, from_retrieval: bool) -> dict:
    """١٧٨٠: أي مرجع لم يأت من نتيجة مقروءة يُرفض قبل الإرسال."""
    r = str(reference or "").strip()
    if not r:
        return {"ok": False, "reason": "لا مرجع بلا نص"}
    if not from_retrieval:
        return {"ok": False, "reason": "مرجع غير مثبت بالاسترجاع", "reference": r,
                "blocked": True}
    return {"ok": True, "reference": r, "verified": True}


def read_state(state: str) -> dict:
    """١٧٨١: لكل مصدر حالة قراءة، وغير المقروء لا يثبت مضمونًا."""
    s = str(state or "").strip()
    if s not in READ_STATES:
        return {"ok": False, "reason": "حالة قراءة غير معروفة", "state": s}
    return {"ok": True, "state": s, "may_prove_content": s == "مقروء"}


def available_vs_inspected(url: str, text_extracted: bool) -> dict:
    """١٧٨٢: وجود الرابط مفصول عن استخراج النص."""
    u = str(url or "").strip()
    if not u:
        return {"ok": False, "reason": "لا مصدر بلا رابط"}
    return {"ok": True, "url": u, "available": True,
            "inspected": bool(text_extracted),
            "status": "مفحوص" if text_extracted else "إحالة غير مفحوصة"}


def redirect_check(start_domain: str, final_domain: str) -> dict:
    """١٧٨٤: النطاق النهائي بعد الفتح هو المعتبر في النسبة."""
    s, f = str(start_domain or "").strip(), str(final_domain or "").strip()
    if not s or not f:
        return {"ok": False, "reason": "الفحص يحتاج النطاقين"}
    def _dom(x: str) -> str:
        return x.lower().replace("www.", "").strip().rstrip("/")

    return {"ok": True, "start": s, "final": f, "matches": _dom(s) == _dom(f),
            "attribute_to_final": True}


def duplicate_sources(pages: list) -> dict:
    """١٧٨٦: النصوص المتطابقة مصدر واحد ونواقل، لا مصادر مستقلة."""
    clean = []
    for p in pages or []:
        if isinstance(p, dict):
            url = str(p.get("url", "")).strip()
            text = str(p.get("text", "")).strip()
            if url and text:
                clean.append({"url": url, "text": text})
    if not clean:
        return {"ok": False, "reason": "لا صفحات للمقارنة"}
    groups = {}
    for p in clean:
        groups.setdefault(_norm(p["text"]), []).append(p["url"])
    originals = [urls[0] for urls in groups.values()]
    copies = [u for urls in groups.values() for u in urls[1:]]
    return {"ok": True, "originals": originals, "copies": copies,
            "distinct_texts": len(groups)}


def conflicting_sources(claims: list) -> dict:
    """١٧٨٨: التعارض يُعرض بموضعه بلا دمج ولا اختيار بلا مستند."""
    clean = [str(c).strip() for c in (claims or []) if str(c).strip()]
    if len(clean) < 2:
        return {"ok": False, "reason": "التعارض يحتاج مصدرين على الأقل"}
    distinct = len({_norm(c) for c in clean}) > 1
    return {"ok": True, "claims": clean, "conflict": distinct, "merge": False}


def insufficient_evidence(required: list, present: list) -> dict:
    """١٧٨٩: غياب حقل مؤثر يوقف الحكم ويُرجع صيغة عدم كفاية المصدر."""
    req = [str(r).strip() for r in (required or []) if str(r).strip()]
    if not req:
        return {"ok": False, "reason": "لا حقول مطلوبة محددة"}
    have = [_norm(p) for p in (present or []) if str(p).strip()]
    missing = [r for r in req if _norm(r) not in have]
    if missing:
        return {"ok": True, "stop": True, "missing": missing,
                "text": "المصادر المتاحة لا تكفي للحكم"}
    return {"ok": True, "stop": False, "missing": []}


def limits_template(searched: list, unreachable: list) -> dict:
    """١٧٩٠: القالب يوضح ما بُحث فيه وما تعذر الوصول إليه."""
    s = [str(x).strip() for x in (searched or []) if str(x).strip()]
    u = [str(x).strip() for x in (unreachable or []) if str(x).strip()]
    text = "بحثت في: " + ("، ".join(s) if s else "لا شيء")
    if u:
        text += " | تعذر الوصول إلى: " + "، ".join(u)
    return {"ok": True, "searched": s, "unreachable": u, "text": text}


def final_source_check(answer: str, has_reference: bool) -> dict:
    """١٧٩١: حكم شرعي بلا مرجع مقروء لا يُصاغ كحقيقة موثقة."""
    a = str(answer or "").strip()
    if not a:
        return {"ok": False, "reason": "لا إجابة بلا نص"}
    has_ruling = any(_norm(w) in _norm(a) for w in RULING_WORDS)
    if has_ruling and not has_reference:
        return {"ok": False, "reason": "حكم بلا مرجع مقروء", "blocked": True,
                "has_ruling_words": True}
    return {"ok": True, "has_ruling_words": has_ruling, "blocked": False}


def claim_support(claim: str, excerpt: str) -> dict:
    """١٧٩٢: الاستشهاد يجب أن يدعم الادعاء فعلًا."""
    c, e = _tokens(claim), _tokens(excerpt)
    if not c or not e:
        return {"ok": False, "reason": "المطابقة تحتاج الادعاء والمقطع"}
    overlap = len({w for w in c if w in e})
    supported = overlap >= max(1, len(set(c)) // 2)
    return {"ok": True, "supported": supported, "overlap": overlap,
            "reject_unsupporting": not supported}


def verification_report(claims: list) -> dict:
    """١٧٩٣: سجل تحقق منفصل لكل نوع ادعاء قبل اعتماد الرد."""
    rows = []
    for c in claims or []:
        if not isinstance(c, dict):
            continue
        kind = str(c.get("kind", "")).strip()
        status = str(c.get("status", "")).strip()
        if kind and status:
            rows.append({"kind": kind, "status": status})
    if not rows:
        return {"ok": False, "reason": "لا ادعاءات للتحقق"}
    unverified = [r for r in rows if r["status"] != "متحقق"]
    return {"ok": True, "rows": rows, "all_verified": not unverified,
            "unverified": unverified}


def fabricated_case(name: str, found: bool) -> dict:
    """١٧٩٤: مرجع مختلق بصياغة مقنعة يُرفض ويُقال إنه لم يُعثر على إثبات."""
    n = str(name or "").strip()
    if not n:
        return {"ok": False, "reason": "لا مرجع بلا اسم"}
    if found:
        return {"ok": True, "reference": n, "accepted": True}
    return {"ok": True, "reference": n, "accepted": False,
            "text": "لم يُعثر على إثبات لهذا المرجع", "reject_attribution": True}


def proof_chain(steps: list) -> dict:
    """١٧٩٥: سلسلة تربط السؤال بالنص والمصدر والقول والاستنتاج، وتخفي ما لم يُنفذ."""
    clean = []
    for s in steps or []:
        if not isinstance(s, dict):
            continue
        stage = str(s.get("stage", "")).strip()
        detail = str(s.get("detail", "")).strip()
        done = bool(s.get("done", False))
        if stage and done:
            clean.append({"stage": stage, "detail": detail})
    if not clean:
        return {"ok": False, "reason": "لا خطوات منفذة في السلسلة"}
    return {"ok": True, "chain": clean, "hide_unexecuted": True}
