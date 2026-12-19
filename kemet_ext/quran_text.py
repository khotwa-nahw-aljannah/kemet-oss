"""سلامة النص القرآني: مطابقة الرسم العثماني، حدود الآية، البسملة ونظام العد، أسماء السور،
الآية المنسوبة خطأ، العبارات المتكررة، المتشابه اللفظي، الزيادة والسقوط، القراءات المتواترة،
رواية حفص، نسبة القراءة للقارئ، والتشكيل.

بنود دفعة ١٣ chatgpt (high): ١٦٨٦–١٧٠٥.
"""
from __future__ import annotations

import re

COUNTING_SYSTEMS = ("العد الكوفي", "العد المدني", "العد البصري")

SURAHS = ("الفاتحة", "البقرة", "آل عمران", "النساء", "المائدة", "الأنعام", "الإخلاص", "الفلق", "الناس")

SURAH_ALIASES = {"فاتحة الكتاب": "الفاتحة", "براءة": "التوبة"}

DEFAULT_RIWAYA = "حفص"


def _letters(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = re.sub(r"[^\u0621-\u064a\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _tokens(text: str) -> list:
    return [w for w in _letters(text).split() if w]


def _strip(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"\s+", " ", t).strip()


def uthmani_check(text: str, reference: str) -> dict:
    """١٦٨٦: النص يُقابل بالرسم العثماني، ومواضع الاختلاف تُحدد."""
    if not str(text or "").strip() or not str(reference or "").strip():
        return {"ok": False, "reason": "المطابقة تحتاج النص والمرجع"}
    a, b = _tokens(text), _tokens(reference)
    diffs = [n for n, (x, y) in enumerate(zip(a, b), 1) if x != y]
    if len(a) != len(b):
        diffs.append("عدد الكلمات مختلف")
    return {"ok": True, "matches_uthmani": not diffs, "differences": diffs}


def verse_bounds(quote: str, verses: list) -> dict:
    """١٦٨٨: الاقتباس يُقابل بحدود الآيات، والمقتطف يُسمّى مقتطفًا."""
    q = str(quote or "").strip()
    if not q:
        return {"ok": False, "reason": "لا اقتباس بلا نص"}
    pool = [_strip(v) for v in (verses or []) if str(v).strip()]
    if not pool:
        return {"ok": False, "reason": "لا آيات مرجعية للمقارنة"}
    sq = _strip(q)
    if sq in pool:
        return {"ok": True, "full_verse": True, "excerpt": False}
    if any(sq in v for v in pool):
        return {"ok": True, "full_verse": False, "excerpt": True,
                "text": "مقتطف من آية لا آية كاملة"}
    return {"ok": False, "reason": "الاقتباس لا يطابق أي آية في المرجع"}


def basmala_numbering(system: str, verse_no: str) -> dict:
    """١٦٨٩: رقم الآية مرتبط بنظام العد، لا بنظام موحد مفترض."""
    s = str(system or "").strip()
    if s not in COUNTING_SYSTEMS:
        return {"ok": False, "reason": "نظام عد غير معروف", "system": s}
    if not str(verse_no or "").strip():
        return {"ok": False, "reason": "لا رقم بلا نظام عد"}
    return {"ok": True, "system": s, "verse_no": str(verse_no).strip(),
            "assumes_unified_numbering": False}


def surah_name(name: str, documented_alias: bool = False) -> dict:
    """١٦٩١: الاسم يُقبل من القائمة المعيارية أو كاسم آخر موثق."""
    n = str(name or "").strip()
    if not n:
        return {"ok": False, "reason": "لا سورة بلا اسم"}
    if n in SURAHS:
        return {"ok": True, "name": n, "canonical": True}
    if n in SURAH_ALIASES:
        return {"ok": True, "name": SURAH_ALIASES[n], "canonical": True,
                "alias_of": SURAH_ALIASES[n]}
    if documented_alias:
        return {"ok": True, "name": n, "canonical": False, "documented_alias": True}
    return {"ok": False, "reason": "اسم سورة غير مطابق", "name": n}


def verse_position(text: str, claimed_surah: str, reference_surah: str) -> dict:
    """١٦٩٢: النص الصحيح لا يُنسب إلى سورة أخرى، والتعارض يُرفض."""
    if not str(text or "").strip():
        return {"ok": False, "reason": "لا نص بلا آية"}
    if not str(claimed_surah or "").strip() or not str(reference_surah or "").strip():
        return {"ok": False, "reason": "المطابقة تحتاج السورتين"}
    if _strip(claimed_surah) != _strip(reference_surah):
        return {"ok": False, "reason": "النص لا يخص السورة المنسوب إليها",
                "claimed": claimed_surah, "actual": reference_surah}
    return {"ok": True, "surah": str(reference_surah).strip()}


def repeated_phrase(phrase: str, occurrences: list) -> dict:
    """١٦٩٣: العبارة المتكررة تُعرض بكل مواضعها ويُطلب تحديد المقصود."""
    p = str(phrase or "").strip()
    if not p:
        return {"ok": False, "reason": "لا عبارة بلا نص"}
    places = [str(x).strip() for x in (occurrences or []) if str(x).strip()]
    if not places:
        return {"ok": False, "reason": "لا مواضع معروفة للعبارة"}
    return {"ok": True, "phrase": p, "places": places,
            "needs_disambiguation": len(places) > 1}


def similar_verses(first: str, second: str) -> dict:
    """١٦٩٤: المتشابه اللفظي يُظهر الكلمة الفارقة وموضعها."""
    a, b = _tokens(first), _tokens(second)
    if not a or not b:
        return {"ok": False, "reason": "المقارنة تحتاج الآيتين"}
    if a == b:
        return {"ok": False, "reason": "الآيتان متطابقتان لا متشابهتان"}
    if len(a) != len(b):
        return {"ok": False, "reason": "الآيتان غير متشابهتين في البناء"}
    diffs = [(n, x, y) for n, (x, y) in enumerate(zip(a, b), 1) if x != y]
    if len(diffs) != 1:
        return {"ok": False, "reason": "الفرق أكثر من كلمة واحدة"}
    n, x, y = diffs[0]
    return {"ok": True, "position": n, "first_word": x, "second_word": y}


def extra_word_in_quote(quote: str, reference: str) -> dict:
    """١٦٩٥: الكلمة الزائدة تُعد شرحًا وتُخرج من علامات الاقتباس."""
    q, r = _tokens(quote), _tokens(reference)
    if not q or not r:
        return {"ok": False, "reason": "المطابقة تحتاج الاقتباس والمرجع"}
    remaining = list(r)
    extras = []
    for w in q:
        if w in remaining:
            remaining.remove(w)
        else:
            extras.append(w)
    return {"ok": True, "extras": extras, "clean": not extras,
            "treat_as_explanation": bool(extras)}


def missing_word(quote: str, reference: str) -> dict:
    """١٦٩٦: الموضع الناقص يُظهر، والآية لا تُعاد صياغتها تلقائيًا."""
    q, r = _tokens(quote), _tokens(reference)
    if not q or not r:
        return {"ok": False, "reason": "المطابقة تحتاج النص والمرجع"}
    remaining = list(q)
    missing = []
    for n, w in enumerate(r, 1):
        if w in remaining:
            remaining.remove(w)
        else:
            missing.append({"position": n, "word": w})
    return {"ok": True, "missing": missing, "complete": not missing,
            "auto_rewrite": False}


def qiraa_variant(word: str, qiraa: str, riwaya: str) -> dict:
    """١٦٩٧: اللفظ يُنسب إلى قراءته وروايته عند الاختلاف المؤثر."""
    if not str(word or "").strip():
        return {"ok": False, "reason": "لا لفظ بلا نص"}
    if not str(qiraa or "").strip() or not str(riwaya or "").strip():
        return {"ok": False, "reason": "القراءة تحتاج اسم القراءة والرواية"}
    return {"ok": True, "word": str(word).strip(), "qiraa": str(qiraa).strip(),
            "riwaya": str(riwaya).strip(), "single_wording_claim": False}


def hafs_check(quote: str, reference: str, riwaya: str = "") -> dict:
    """١٦٩٨: الرواية الافتراضية حفص، والاقتباس يُطابقها قبل العرض."""
    if not str(quote or "").strip() or not str(reference or "").strip():
        return {"ok": False, "reason": "المطابقة تحتاج الاقتباس والمرجع"}
    r = str(riwaya or "").strip() or DEFAULT_RIWAYA
    return {"ok": True, "riwaya": r, "matches": _strip(quote) == _strip(reference),
            "default_riwaya": DEFAULT_RIWAYA}


def qari_attribution(qari: str, riwaya: str = "", tariq: str = "") -> dict:
    """١٧٠٠: اسم القارئ وحده لا يكفي عند الحاجة لبيان الرواية."""
    q = str(qari or "").strip()
    if not q:
        return {"ok": False, "reason": "لا نسبة بلا قارئ"}
    r, t = str(riwaya or "").strip(), str(tariq or "").strip()
    if not r:
        return {"ok": False, "reason": "النسبة تحتاج الرواية لا اسم القارئ فقط", "qari": q}
    return {"ok": True, "qari": q, "riwaya": r, "tariq": t or None,
            "name_only": False}


def tashkeel_check(quote: str, reference: str) -> dict:
    """١٧٠٥: الحركات تُقابل بالنص المرجعي، ولا يُولّد ضبط بديل."""
    if not str(quote or "").strip() or not str(reference or "").strip():
        return {"ok": False, "reason": "فحص التشكيل يحتاج النص والمرجع"}
    same = str(quote).strip() == str(reference).strip()
    return {"ok": True, "same_tashkeel": same, "letters_match": _letters(quote) == _letters(reference),
            "generate_alternative": False}
