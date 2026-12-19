"""عرض خفيف على الهاتف (gemini batch 08 medium): نص عربي واضح بلا زخارف، إيقاف المعاينات، تخفيف الصور،
أسئلة نعم/لا واختيار، تنظيف سياق الجلسة، خمس عبارات للدرس، قالب إجابة مقالية قصير، تثبيت آخر سؤال،
عرض الأرقام والرموز، تجميع المراجعة الأسبوعية، أقصى طول للرد، وإعادة إرسال خفيفة.

بنود: ٧٩١، ٧٩٣، ٧٩٦، ٧٩٧، ٧٩٨، ٨٠٢، ٨٠٤، ٨٠٦، ٨٠٩، ٨١٠، ٨١٢، ٨١٣.
"""
from __future__ import annotations

import re

HEAVY_SYMBOLS = ("★", "☆", "◆", "●", "➤", "✔", "✖", "🎯", "🔥", "✨", "📌")

QUICK_KINDS = ("اختيار من متعدد", "صواب وخطأ")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def plain_arabic(text: str, simplify_diacritics: bool = True) -> dict:
    """٧٩١: نص عربي صريح بلا رموز أو زخارف ثقيلة."""
    t = str(text or "")
    if not t.strip():
        return {"ok": False, "reason": "التبسيط يحتاج نصًا"}
    heavy = [s for s in HEAVY_SYMBOLS if s in t]
    out = t
    for s in heavy:
        out = out.replace(s, "")
    if simplify_diacritics:
        out = re.sub(r"[\u064b-\u0652]", "", out)
    return {"ok": True, "text": _w(out), "removed_symbols": heavy,
            "plain": not heavy}






















