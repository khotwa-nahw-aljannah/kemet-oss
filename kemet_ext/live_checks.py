"""التحقق السريع والمقارنة الحالية على البحث الموجود (gemini 02: البندان ١٧٣ و١٩٧).

مفيش مزوّد جديد ومفيش مفتاح: الدوال دي بتستهلك `websearch.Outcome` اللي بيجي من
`websearch.search` (ويكيبيديا + SearXNG محلي، الاتنين مجانيين)، وبتقرر على أساس
النتايج اللي رجعت فعلًا. لو البحث ما اتنفذش أو رجع فاضي، الرد بيقول كده — مش
بيخترع مصدر ولا بيدّعي تحقق.
"""
from __future__ import annotations

import re


def _tokens(text) -> set:
    t = re.sub(r"[^\w\u0621-\u064A]+", " ", str(text or "").lower())
    return {w for w in t.split() if len(w) > 2}


def quick_verify(claim: str, outcome, min_overlap: int = 2) -> dict:
    """١٧٣: تحقق سريع — ادعاء مقابل نتايج بحث حقيقية، والحكم بالأدلة اللي رجعت."""
    c = str(claim or "").strip()
    if not c:
        return {"ok": False, "verdict": "محتاج الادعاء"}
    ok = bool(getattr(outcome, "ok", False))
    results = list(getattr(outcome, "results", []) or [])
    reason = str(getattr(outcome, "reason", "") or "")
    if not ok:
        return {"ok": True, "verified": False, "searched": False, "reason": reason,
                "verdict": ("مش قادر أتحقق دلوقتي" + (f": {reason}" if reason else "")
                            + " — مش هقول إن المعلومة غلط")}
    if not results:
        return {"ok": True, "verified": False, "searched": True, "sources": [],
                "verdict": "بحثت وملقتش مصدر — الادعاء لسه غير مؤكد"}
    ct = _tokens(c)
    matches = []
    for r in results:
        rt = _tokens(getattr(r, "title", "")) | _tokens(getattr(r, "snippet", ""))
        overlap = len(ct & rt)
        if overlap >= min_overlap:
            matches.append({"title": getattr(r, "title", ""), "url": getattr(r, "url", ""),
                            "overlap": overlap})
    if not matches:
        return {"ok": True, "verified": False, "searched": True,
                "sources": [getattr(r, "url", "") for r in results[:5]],
                "verdict": "النتايج مش مسنودة للادعاء — غير مؤكد"}
    matches.sort(key=lambda m: -m["overlap"])
    return {"ok": True, "verified": True, "searched": True, "matches": matches,
            "verdict": f"الادعاء مسنود بـ{len(matches)} مصدر — أولهم: {matches[0]['title']}"}


def compare_current(first: str, second: str, criteria, outcomes) -> dict:
    """١٩٧: مقارنة خيارات حالية — خلية لكل معيار، واللي بلا دليل يفضل «مش متأكد»."""
    a, b = str(first or "").strip(), str(second or "").strip()
    cs = [str(c).strip() for c in (criteria or []) if str(c).strip()]
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الخيارين"}
    if not cs:
        return {"ok": False, "verdict": "محتاج معايير المقارنة"}
    outs = list(outcomes or [])
    if len(outs) != 2:
        return {"ok": False, "verdict": "محتاج نتيجة بحث لكل خيار"}
    rows = []
    for c in cs:
        cells = []
        for side, out in ((a, outs[0]), (b, outs[1])):
            if not getattr(out, "ok", False) or not getattr(out, "results", None):
                cells.append({"side": side, "value": "مش متأكد", "evidence": None})
                continue
            hit = None
            ct = _tokens(c)
            for r in out.results:
                if ct & (_tokens(getattr(r, "title", "")) | _tokens(getattr(r, "snippet", ""))):
                    hit = getattr(r, "url", "")
                    break
            cells.append({"side": side, "value": "عندها دليل" if hit else "مش متأكد",
                          "evidence": hit})
        rows.append({"criterion": c, "cells": cells})
    covered = sum(1 for r in rows for cell in r["cells"] if cell["evidence"])
    total = len(rows) * 2
    return {"ok": True, "first": a, "second": b, "rows": rows,
            "covered": covered, "total": total,
            "rule": "الخلية بلا دليل تفضل «مش متأكد» — مفيش تخمين",
            "verdict": f"{covered} خلية بدليل من {total}"}
