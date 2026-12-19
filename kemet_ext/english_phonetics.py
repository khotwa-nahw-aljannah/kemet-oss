"""أصوات الإنجليزية: وصف موضع اللسان والشفتين، التمييز بين صوتين، التشديد داخل الكلمة، الفرق بين النطق
والتهجئة، وتقييم وضوح القراءة الجهرية.

بنود دفعة ١٧ chatgpt (high): ٢٣٧٥–٢٣٨٩.
"""
from __future__ import annotations

import re


def _w(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _pairs(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def sound_position(tongue: str, lips: str, examples) -> dict:
    """٢٣٧٥: وصف مبسط لموضع اللسان والشفتين مع أمثلة مكتوبة."""
    t, l = _w(tongue), _w(lips)
    if not t or not l:
        return {"ok": False, "reason": "الوصف يحتاج موضع اللسان والشفتين"}
    ex = _pairs(examples)
    if not ex:
        return {"ok": False, "reason": "الوصف يحتاج أمثلة"}
    return {"ok": True, "tongue": t, "lips": l, "examples": ex}


def minimal_pair(word_a: str, word_b: str, audio: bool = False) -> dict:
    """٢٣٧٧: زوج صوتي وأمثلة، وتحديد الكلمة المسموعة عند توفر الصوت."""
    a, b = _w(word_a), _w(word_b)
    if not a or not b:
        return {"ok": False, "reason": "التمييز يحتاج كلمتين"}
    if a == b:
        return {"ok": False, "reason": "الكلمتان متطابقتان"}
    return {"ok": True, "pair": [a, b], "audio": bool(audio),
            "ask_which_heard": bool(audio)}


def word_stress(word: str, stressed_syllable: int = -1) -> dict:
    """٢٣٧٩: المقطع المشدد بعلامة واضحة ثم إعادة القراءة."""
    w = _w(word)
    if not w:
        return {"ok": False, "reason": "التدريب يحتاج كلمة"}
    try:
        idx = int(stressed_syllable)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "رقم المقطع غير صالح"}
    return {"ok": True, "word": w, "stressed": idx if idx >= 0 else None,
            "mark": "ˈ", "read_again": True}


def spelling_vs_sound(letter: str, words) -> dict:
    """٢٣٨٣: حرف يظهر بأصوات مختلفة، وكلمات توضح اختلاف الصوت."""
    l = _w(letter)
    if not l:
        return {"ok": False, "reason": "المقارنة تحتاج حرفًا"}
    ws = _pairs(words)
    if len(ws) < 2:
        return {"ok": False, "reason": "المقارنة تحتاج كلمتين على الأقل"}
    return {"ok": True, "letter": l, "words": ws, "sound_varies": True}


def reading_clarity(recording: bool, unrecognised=0, speed_issue: bool = False) -> dict:
    """٢٣٨٩: الكلمات التي تعذر التعرف عليها، وفصل الوضوح عن السرعة."""
    try:
        n = int(unrecognised)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "عدد الكلمات غير صالح"}
    if n < 0:
        return {"ok": False, "reason": "عدد الكلمات غير صالح"}
    if not recording and n:
        return {"ok": False, "reason": "لا كلمات متعذرة بلا تسجيل"}
    return {"ok": True, "recording": bool(recording), "unrecognised": n,
            "clarity_separate_from_speed": True, "speed_issue": bool(speed_issue)}
