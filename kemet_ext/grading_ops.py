"""عمليات التصحيح وإثبات الدرجة (chatgpt batch 07 medium): بطاقة إثبات الدرجة، مقارنة نسختي النموذج،
اختلاف المصححين، ثبات التصحيح، الإجابة المطولة، النسخ السطحي، دقة الكسور، ترتيب الصفحات، اتجاه الكتابة،
اختلاف القراءتين، الكتابة المختلطة، اتصال الجمل، المزود البطيء، سجل التحويل، صلاحية الأدلة، الاعتراض
بالمعرف، دليل الطالب المضاد، والإجابات الذهبية المتنازع عليها.

بنود: ٨٠٢، ٨١٢، ٨٢٠، ٨٢٣، ٨٢٦، ٨٢٧، ٨٣٤، ٨٤٣، ٨٤٥، ٨٤٧، ٨٤٨، ٨٥٠، ٨٦٣، ٨٦٥، ٨٧٦، ٨٧٨، ٨٨٢، ٨٩٣.
"""
from __future__ import annotations

import re

DISAGREEMENT_CAUSES = ("فهم السؤال", "المرجع", "تقدير الصياغة")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out








def reorder_stability(scores_by_order) -> dict:
    """٨٢٣: ثبات الدرجة عند إعادة ترتيب الفقرات."""
    if not isinstance(scores_by_order, (list, tuple)) or len(scores_by_order) < 2:
        return {"ok": False, "reason": "الاختبار يحتاج نسختين على الأقل"}
    try:
        vals = [float(x) for x in scores_by_order]
    except (TypeError, ValueError):
        return {"ok": False, "reason": "درجات غير صالحة"}
    spread = round(max(vals) - min(vals), 2)
    return {"ok": True, "scores": vals, "spread": spread, "stable": spread <= 1.0}


def coverage_over_length(required, answer: str) -> dict:
    """٨٢٦: تغطية المطلوب بمعزل عن عدد الكلمات."""
    rq = _list(required)
    a = _w(answer)
    if not rq:
        return {"ok": False, "reason": "المراجعة تحتاج العناصر المطلوبة"}
    if not a:
        return {"ok": False, "reason": "المراجعة تحتاج إجابة"}
    hit = [r for r in rq if r in a]
    ratio = round(len(hit) / len(rq), 2)
    return {"ok": True, "words": len(a.split()), "hit": hit, "ratio": ratio,
            "focused": ratio >= 0.6, "ignore_length": True}


def copied_with_surface_change(student: str, source: str = "", applied_correctly: bool = None) -> dict:
    """٨٢٧: كشف النسخ السطحي وفصل التشابه النصي عن صحة التطبيق."""
    s, src = _w(student), _w(source)
    if not s:
        return {"ok": False, "reason": "الكشف يحتاج إجابة الطالب"}
    if not src:
        return {"ok": True, "student": s, "source": None, "similarity": None,
                "ask_source": True}
    sw = {w for w in re.split(r"\s+", s) if len(w) > 3}
    rw = {w for w in re.split(r"\s+", src) if len(w) > 3}
    sim = round(len(sw & rw) / max(1, len(sw | rw)), 2)
    return {"ok": True, "student": s, "source": src, "similarity": sim,
            "surface_copy": sim >= 0.8,
            "application_checked_separately": applied_correctly is not None,
            "applied_correctly": applied_correctly}




def page_order(numbers, ambiguous: bool = False) -> dict:
    """٨٤٣: ترتيب الصفحات وفق الدليل المرئي مع طلب التأكيد عند الالتباس."""
    try:
        ns = [int(x) for x in (numbers or [])]
    except (TypeError, ValueError):
        return {"ok": False, "reason": "أرقام صفحات غير صالحة"}
    if not ns:
        return {"ok": False, "reason": "التدقيق يحتاج أرقام صفحات"}
    ordered = sorted(ns)
    gaps = [b - a for a, b in zip(ordered, ordered[1:]) if b - a != 1]
    return {"ok": True, "given": ns, "ordered": ordered,
            "was_ordered": ns == ordered, "gaps": gaps,
            "ask_confirmation": bool(ambiguous or gaps)}


def writing_direction(direction: str, sample_text: str = "") -> dict:
    """٨٤٥: اتجاه السطر والمنطقة النصية قبل استخراج الكلمات."""
    d = _w(direction)
    if d not in ("يمين إلى يسار", "يسار إلى يمين", "مختلط"):
        return {"ok": False, "reason": "اتجاه غير معروف"}
    sample = _w(sample_text)
    return {"ok": True, "direction": d, "sample": sample or None,
            "check_sequence": True, "needs_confirmation": d == "مختلط"}


def two_readings(first: str, second: str) -> dict:
    """٨٤٧: قراءتان مستقلتان، وعرض الكلمات المختلف عليها فقط."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج قراءتين"}
    aw = a.split()
    bw = b.split()
    diffs = [x for x, y in zip(aw, bw) if x != y]
    if len(aw) != len(bw):
        diffs.append("اختلاف في عدد الكلمات")
    return {"ok": True, "differing_words": diffs,
            "agree": not diffs, "show_only_differences": True}


def mixed_script(segments) -> dict:
    """٨٤٨: فصل المقاطع العربية والعددية والرمزية وإعادة تركيبها بمواضعها."""
    rows = []
    for i, s in enumerate(segments or []):
        if not isinstance(s, dict):
            continue
        kind = _w(s.get("kind"))
        text = _w(s.get("text"))
        if kind not in ("عربي", "عددي", "رمزي") or not text:
            return {"ok": False, "reason": "مقطع غير صالح", "index": i}
        rows.append({"kind": kind, "text": text, "position": i})
    if not rows:
        return {"ok": False, "reason": "المراجعة تحتاج مقاطع"}
    return {"ok": True, "segments": rows, "keep_positions": True,
            "kinds": sorted({r["kind"] for r in rows})}


def sentence_join(text: str) -> dict:
    """٨٥٠: فحص اتصال الجمل عند اختلاف التقسيم بعد استخراج النص."""
    t = _w(text)
    if not t:
        return {"ok": False, "reason": "الفحص يحتاج نصًا"}
    endings = len(re.findall(r"[.؟!]\s*$", t))
    breaks = len(re.findall(r"\n", text))
    return {"ok": True, "text": t, "has_final_punctuation": bool(endings),
            "line_breaks": breaks, "meaning_changes_with_split": breaks > 0}


def slow_provider(timings, limit_ms: float = 0) -> dict:
    """٨٦٣: كشف المزود البطيء قبل إرسال الطلب وتحويل المسار."""
    rows = []
    for t in timings or []:
        if not isinstance(t, dict):
            continue
        name = _w(t.get("provider"))
        try:
            ms = float(t.get("ms"))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "زمن غير صالح"}
        if not name:
            continue
        rows.append({"provider": name, "ms": ms})
    if not rows:
        return {"ok": False, "reason": "الكشف يحتاج قياسات"}
    try:
        lim = float(limit_ms)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "حد التأخير غير صالح"}
    if lim <= 0:
        return {"ok": False, "reason": "الكشف يحتاج حد تأخير معلنًا"}
    slow = [r["provider"] for r in rows if r["ms"] > lim]
    return {"ok": True, "rows": rows, "limit_ms": lim, "slow": slow,
            "switch_route": bool(slow)}


def log_switch(first_provider: str, reason: str = "", second_provider: str = "",
               result: str = "") -> dict:
    """٨٦٥: سجل سبب التحويل والمزود البديل والنتيجة."""
    f = _w(first_provider)
    if not f:
        return {"ok": False, "reason": "السجل يحتاج المزود الأول"}
    r = _w(reason)
    if not r:
        return {"ok": False, "reason": "السجل يحتاج سبب تعذر المزود الأول"}
    return {"ok": True, "first": f, "reason": r,
            "second": _w(second_provider) or None,
            "result": _w(result) or None, "complete": bool(_w(second_provider) and _w(result))}


def evidence_validity(reference: str, version: str = "", still_exists: bool = False) -> dict:
    """٨٧٦: ربط الإحالة بإصدار المرجع وبصمته، والتحقق من بقاء الإصدار."""
    r = _w(reference)
    if not r:
        return {"ok": False, "reason": "التحقق يحتاج إحالة"}
    return {"ok": True, "reference": r, "version": _w(version) or None,
            "still_exists": bool(still_exists),
            "show_old_report": bool(still_exists),
            "warn_stale": not still_exists}


def objection(item_id: str, objection_text: str = "") -> dict:
    """٨٧٨: لكل بند معرف ظاهر، والاعتراض يُربط به دون إعادة تفسير التقرير."""
    i = _w(item_id)
    if not i:
        return {"ok": False, "reason": "الاعتراض يحتاج معرف البند"}
    return {"ok": True, "item_id": i, "objection": _w(objection_text) or None,
            "linked_to_item": True, "reinterpret_report": False}


def counter_evidence(item_id: str, kind: str = "", content: str = "") -> dict:
    """٨٨٢: دليل الطالب المضاد يُرفق ويُربط بالبند ويعاد فحصه."""
    i = _w(item_id)
    if not i:
        return {"ok": False, "reason": "الدليل يحتاج معرف البند"}
    k = _w(kind)
    if k not in ("صورة الصفحة", "مقتطف النص"):
        return {"ok": False, "reason": "نوع دليل غير معروف",
                "known": ["صورة الصفحة", "مقتطف النص"]}
    c = _w(content)
    if not c:
        return {"ok": False, "reason": "الدليل يحتاج محتواه"}
    return {"ok": True, "item_id": i, "kind": k, "content": c,
            "recheck": True, "attached": True}


def disputed_gold(answer_id: str, source: str = "", conflict: bool = False) -> dict:
    """٨٩٣: تسجيل مصدر اعتماد الإجابة الذهبية، وإعادة فتح المتنازع عليه."""
    a = _w(answer_id)
    if not a:
        return {"ok": False, "reason": "المراجعة تحتاج معرف الإجابة"}
    s = _w(source)
    return {"ok": True, "answer": a, "source": s or None,
            "needs_source": not bool(s), "conflict": bool(conflict),
            "reopen": bool(conflict)}
