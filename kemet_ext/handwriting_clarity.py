"""وضوح الكتابة اليدوية في الإجابة: قابلية قراءة السطر، المسافات بين الكلمات، الحروف المتشابهة، النقط
العربية، وضوح الإجابة من مسافة القراءة، سرعة الكتابة المقروءة، الكلمات خارج السياق، وقراءة الإجابة دون
معرفة محتواها.

بنود دفعة ١٨ chatgpt (high): ٢٤٧٥–٢٤٩٧.
"""
from __future__ import annotations

import re

CONFUSABLE_PAIRS = (("ب", "ت", "ث"), ("د", "ذ"), ("ر", "ز"), ("س", "ش"), ("ص", "ض"),
                    ("ط", "ظ"), ("ع", "غ"), ("ف", "ق"))

DOTS = ("نقط", "إعجام")


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _score(value, label: str) -> float:
    try:
        s = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صالح")
    if not 0.0 <= s <= 10.0:
        raise ValueError(f"{label} خارج المدى من ٠ إلى ١٠")
    return s


def line_readability(score, samples=0) -> dict:
    """٢٤٧٥: قابلية قراءة السطر المكتوب بيد الطالب."""
    try:
        s = _score(score, "درجة الوضوح")
        n = int(samples)
    except ValueError as exc:
        return {"ok": False, "reason": str(exc)}
    if n < 1:
        return {"ok": False, "reason": "المقياس يحتاج سطرًا واحدًا على الأقل"}
    return {"ok": True, "score": s, "samples": n, "readable": s >= 6.0,
            "needs_practice": s < 6.0}


def word_spacing(gaps) -> dict:
    """٢٤٧٦: المسافات بين الكلمات منتظمة أم متلاصقة."""
    gs = []
    for g in gaps or []:
        try:
            gs.append(float(g))
        except (TypeError, ValueError):
            return {"ok": False, "reason": "قيمة مسافة غير صالحة"}
    if len(gs) < 2:
        return {"ok": False, "reason": "المدرب يحتاج مسافتين على الأقل"}
    mean = sum(gs) / len(gs)
    spread = max(gs) - min(gs)
    return {"ok": True, "mean": round(mean, 2), "spread": round(spread, 2),
            "even": spread <= mean, "too_tight": mean < 1.0}


def confusable_letters(text: str) -> dict:
    """٢٤٧٩: الحروف المتشابهة التي قد تلتبس في الكتابة."""
    t = _w(text)
    if not t:
        return {"ok": False, "reason": "التدريب يحتاج كلمة أو سطرًا"}
    present = []
    for group in CONFUSABLE_PAIRS:
        found = [c for c in group if c in t]
        if len(found) > 1:
            present.append(found)
    return {"ok": True, "text": t, "confusable_groups": present,
            "practice_needed": bool(present)}


def arabic_dots(text: str) -> dict:
    """٢٤٨٠: نقط الحروف العربية وإعجامها."""
    t = _w(text)
    if not t:
        return {"ok": False, "reason": "التدريب يحتاج نصًا"}
    dotted = [c for c in t if c in "بتثنيزذشضصظغفق"]
    return {"ok": True, "text": t, "dotted_letters": len(dotted),
            "check_points": True}


def readable_from_distance(words_read: int, total_words: int, distance_cm=None) -> dict:
    """٢٤٨٥: وضوح الإجابة من مسافة القراءة."""
    try:
        r = int(words_read)
        t = int(total_words)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد الكلمات غير صالح"}
    if t < 1 or r < 0 or r > t:
        return {"ok": False, "reason": "عدد الكلمات غير صالح"}
    ratio = round(r / t, 2)
    return {"ok": True, "read_ratio": ratio, "clear": ratio >= 0.9,
            "distance_cm": distance_cm}


def writing_speed(letters: int, seconds: int) -> dict:
    """٢٤٨٨: سرعة الكتابة المقروءة، لا السرعة وحدها."""
    try:
        l = int(letters)
        s = int(seconds)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "قيمة غير صالحة"}
    if l < 1 or s < 1:
        return {"ok": False, "reason": "قيمة غير صالحة"}
    per_min = round(l / (s / 60), 1)
    return {"ok": True, "letters_per_minute": per_min,
            "speed_alone_is_not_quality": True}


def words_out_of_context(words) -> dict:
    """٢٤٨٩: اختبار وضوح الكلمات منفصلة عن السياق."""
    ws = []
    for w in words or []:
        s = _w(w)
        if s and s not in ws:
            ws.append(s)
    if len(ws) < 2:
        return {"ok": False, "reason": "الاختبار يحتاج كلمتين على الأقل"}
    return {"ok": True, "words": ws, "ask_without_context": True}


def read_without_knowing(text: str, guessed_correctly: bool = False) -> dict:
    """٢٤٩٧: قراءة الإجابة دون معرفة محتواها المسبق."""
    t = _w(text)
    if not t:
        return {"ok": False, "reason": "الاختبار يحتاج إجابة مكتوبة"}
    return {"ok": True, "text": t, "guessed_correctly": bool(guessed_correctly),
            "blind_read": True}
