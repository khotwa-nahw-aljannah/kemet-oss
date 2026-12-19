"""تدريب الخط (chatgpt batch 03 medium): مدقق الخط العربي، تدريب النسخ، مقارنة خطوط الطالب،
ودفتر التعبير اليومي.

بنود: ١٧١، ١٧٢، ١٧٤، ١٧٨.
"""
from __future__ import annotations

import re

SCRIPT_RULES = {"حجم": "تساوي حجم الحروف", "تشكيل": "وضوح التشكيل فوق وتحت",
                "تباعد": "تباعد متساوي بين الكلمات", "سطر": "الالتزام بالسطر"}


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def script_check(issues, rule: str = "") -> dict:
    """١٧١: مدقق الخط العربي — الملاحظات مربوطة بقاعدة معروفة، والغامض مرفوض."""
    is_ = _list(issues)
    if not is_:
        return {"ok": False, "verdict": "محتاج ملاحظات الخط"}
    r = _w(rule)
    if r:
        if r not in SCRIPT_RULES:
            return {"ok": False, "verdict": "القاعدة لازم: " + "، ".join(SCRIPT_RULES)}
        return {"ok": True, "rule": r, "fix": SCRIPT_RULES[r], "issues": is_,
                "verdict": f"{r}: {SCRIPT_RULES[r]}"}
    unknown = [i for i in is_ if i not in SCRIPT_RULES]
    if unknown:
        return {"ok": False, "verdict": "ملاحظات مش مربوطة بقاعدة: " + "، ".join(unknown)}
    return {"ok": True, "issues": is_,
            "fixes": [{"issue": i, "fix": SCRIPT_RULES[i]} for i in is_],
            "verdict": f"{len(is_)} ملاحظة بقاعدة وعلاج"}


def copy_drill(source: str, copy: str) -> dict:
    """١٧٢: تدريب النسخ — المقارنة على الكلمات لا على الإحساس بالجودة."""
    s, c = _w(source), _w(copy)
    if not s:
        return {"ok": False, "verdict": "محتاج النص الأصلي"}
    if not c:
        return {"ok": False, "verdict": "محتاج النسخة المكتوبة"}
    sw, cw = s.split(), c.split()
    missing = [w for w in sw if w not in cw]
    extra = [w for w in cw if w not in sw]
    same_order = all(w in cw for w in sw)
    return {"ok": True, "missing": missing[:10], "extra": extra[:10],
            "order_ok": same_order,
            "verdict": (f"ناقص {len(missing)} كلمة" if missing else "النسخ كامل") +
                       (f"، وزايد {len(extra)}" if extra else "")}


def compare_samples(samples) -> dict:
    """١٧٤: مقارنة خطوط الطالب — تطور واضح مش انطباع."""
    rows = []
    for s in samples or []:
        if not isinstance(s, dict):
            continue
        date = _w(s.get("date"))
        try:
            score = float(s.get("score"))
        except (TypeError, ValueError):
            return {"ok": False, "verdict": "درجة العينة لازم رقم"}
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            return {"ok": False, "verdict": "تاريخ العينة لازم YYYY-MM-DD"}
        rows.append({"date": date, "score": score})
    if len(rows) < 2:
        return {"ok": False, "verdict": "محتاج عينتين على الأقل للمقارنة"}
    rows.sort(key=lambda r: r["date"])
    diff = round(rows[-1]["score"] - rows[0]["score"], 1)
    return {"ok": True, "samples": rows, "change": diff,
            "verdict": ("تحسّن" if diff > 0 else "تراجع" if diff < 0 else "ثابت") +
                       f" بمقدار {abs(diff)} نقطة"}


def daily_writing(entries) -> dict:
    """١٧٨: دفتر التعبير اليومي — مدخل بتاريخه، ومفيش مدخل بلا تاريخ."""
    rows = []
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        date = _w(e.get("date"))
        text = _w(e.get("text"))
        if not text:
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            return {"ok": False, "verdict": "كل مدخل محتاج تاريخ YYYY-MM-DD"}
        rows.append({"date": date, "text": text, "words": len(text.split())})
    if not rows:
        return {"ok": False, "verdict": "محتاج مدخلات التعبير"}
    rows.sort(key=lambda r: r["date"])
    return {"ok": True, "entries": rows, "count": len(rows),
            "verdict": f"{len(rows)} مدخل، آخرهم {rows[-1]['words']} كلمة"}
