"""مراجعة القراءة الجهرية والشرح الشفهي المتقدم: مراجعة شاملة للقراءة، الشواهد الشعرية،
النصوص الشرعية، نطق الآيات مع تمييز خطأ النطق من خطأ التفريغ، أحكام النون صوتيًا، الوقف
والابتداء، نطق التعريفات، شرح خطوات المسألة، التناقض في الشرح، اكتمال الإجابة، شرح الدليل،
شرح القاعدة الأصولية، قراءة المتون، وقراءة الشواهد النحوية.

بنود دفعة ١١ chatgpt (high): ١٤٠٢–١٤٣٧.
"""
from __future__ import annotations

import re

NOON_SOUND = {"إظهار": "نون واضحة بغير غنة", "إدغام بغنة": "نون تدغم مع غنة حركتين",
              "إدغام بغير غنة": "نون تدغم بغير غنة", "إقلاب": "نون تتحول ميمًا مخفاة",
              "إخفاء": "نون مخفاة بغنة حركتين"}

CONTRADICTION_PAIRS = (("جائز", "محرم"), ("واجب", "سنة"), ("صحيح", "باطل"),
                       ("فرض", "مندوب"), ("حلال", "حرام"))


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _coverage(expected: str, heard: str) -> dict:
    exp, got = _norm(expected).split(), _norm(heard).split()
    if not exp or not got:
        return {"ok": False, "verdict": "محتاج النصين"}
    matched = sum(1 for a, b in zip(exp, got) if a == b)
    return {"ok": True, "matched": matched, "expected_words": len(exp),
            "coverage": round(matched / len(exp), 2)}


def loud_reading_review(meta: dict, errors) -> dict:
    """مراجع شامل للقراءة الجهرية (البند ١٤٠٢)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات قراءة"}
    rows = [str(e) for e in (errors or []) if str(e).strip()]
    pace = float(meta.get("words_per_minute", 0))
    clarity = float(meta.get("clarity", 0))
    notes = []
    if pace and pace < 60:
        notes.append("القراءة بطيئة جدًا")
    if pace > 200:
        notes.append("القراءة سريعة جدًا")
    if clarity < 0.6:
        notes.append("الوضوح ضعيف")
    if rows:
        notes.append(f"{len(rows)} خطأ")
    return {"ok": not notes, "notes": notes, "errors": len(rows), "pace": pace,
            "verdict": ("قراءة سليمة" if not notes else " | ".join(notes))}


def poetry_reading(expected: str, heard: str) -> dict:
    """مدرب قراءة الشواهد الشعرية (البند ١٤٠٥)."""
    base = _coverage(expected, heard)
    if not base["ok"]:
        return base
    exp = _norm(expected).split()
    got = _norm(heard).split()
    breaks = [i + 1 for i, (a, b) in enumerate(zip(exp, got)) if a != b]
    ok = base["coverage"] >= 0.9 and not breaks
    return {"ok": ok, "coverage": base["coverage"], "breaks": breaks[:5],
            "verdict": (f"الشاهد متقن (تغطية {base['coverage']:.0%})" if ok
                        else f"اضطراب في {len(breaks)} موضع — تغطية {base['coverage']:.0%}")}


def sharia_text_reading(expected: str, heard: str) -> dict:
    """مدرب قراءة النصوص الشرعية الطويلة (البند ١٤٠٧)."""
    base = _coverage(expected, heard)
    if not base["ok"]:
        return base
    exp = _norm(expected).split()
    got = _norm(heard).split()
    missing = [w for w in exp if w not in got]
    ok = base["coverage"] >= 0.85 and len(missing) <= max(2, len(exp) // 10)
    return {"ok": ok, "coverage": base["coverage"], "missing": missing[:6],
            "verdict": (f"النص اتقرا بوضوح (تغطية {base['coverage']:.0%})" if ok
                        else f"ناقص {len(missing)} كلمة — تغطية {base['coverage']:.0%}")}


def quran_reading(expected: str, heard: str, transcript_confidence: float) -> dict:
    """مراجع نطق الآيات مع تمييز خطأ النطق من خطأ التفريغ (البند ١٤٠٨)."""
    base = _coverage(expected, heard)
    if not base["ok"]:
        return base
    conf = float(transcript_confidence)
    if not 0 <= conf <= 1:
        return {"ok": False, "verdict": "ثقة التفريغ لازم تكون بين ٠ و١"}
    if base["coverage"] >= 0.95:
        return {"ok": True, "cause": None, "coverage": base["coverage"],
                "verdict": "الآية متقنة"}
    if conf < 0.7:
        return {"ok": False, "cause": "التفريغ", "coverage": base["coverage"],
                "verdict": "الفرق غالبًا من التفريغ مش من النطق — راجع التسجيل"}
    return {"ok": False, "cause": "النطق", "coverage": base["coverage"],
            "verdict": f"خطأ نطق حقيقي (تغطية {base['coverage']:.0%})"}


def noon_rule_sound(rule: str, letter: str = "") -> dict:
    """ربط حكم النون الساكنة بصورته الصوتية (البند ١٤١١)."""
    sound = NOON_SOUND.get(str(rule or "").strip())
    if not sound:
        return {"ok": False, "verdict": "حكم تجويدي غير معروف"}
    return {"ok": True, "rule": rule, "sound": sound, "letter": letter,
            "verdict": f"{rule} صوتيًا: {sound}"}


def waqf_check(stop_word: str, next_word: str, changes_meaning: bool) -> dict:
    """مراجع الوقف والابتداء: وقف يغيّر المعنى (البند ١٤١٣)."""
    stop, nxt = str(stop_word or "").strip(), str(next_word or "").strip()
    if not stop:
        return {"ok": False, "verdict": "مفيش موضع وقف محدد"}
    if changes_meaning:
        return {"ok": False, "stop": stop, "next": nxt,
                "advice": "كمّل من غير وقف أو قف بعد كلمة تانية",
                "verdict": f"الوقف على «{stop}» يغيّر المعنى"}
    return {"ok": True, "stop": stop, "next": nxt, "verdict": f"الوقف على «{stop}» سليم"}


def definition_delivery(term: str, expected_terms, heard: str) -> dict:
    """مدرب نطق التعريفات الاصطلاحية (البند ١٤١٩)."""
    said = _norm(heard)
    terms = [str(t) for t in (expected_terms or []) if str(t).strip()]
    if not str(term or "").strip():
        return {"ok": False, "verdict": "مفيش مصطلح"}
    if not said:
        return {"ok": False, "verdict": "مفيش نطق مسموع"}
    if not terms:
        return {"ok": False, "verdict": "مفيش ألفاظ مرجعية للتعريف"}
    missing = [t for t in terms if _norm(t) not in said]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"نطق التعريف سليم ({len(terms)} لفظ)" if not missing
                        else "ألفاظ مشوهة أو ناقصة: " + "، ".join(missing))}


def steps_explanation(steps, transcript: str) -> dict:
    """مدرب شرح خطوات المسألة بصوت مترابط (البند ١٤٢٤)."""
    rows = [str(s) for s in (steps or []) if str(s).strip()]
    said = _norm(transcript)
    if not rows:
        return {"ok": False, "verdict": "مفيش خطوات محددة"}
    if not said:
        return {"ok": False, "verdict": "مفيش شرح مسموع"}
    positions = []
    for s in rows:
        idx = said.find(_norm(s))
        positions.append(idx)
    missing = [rows[i] for i, p in enumerate(positions) if p < 0]
    if missing:
        return {"ok": False, "missing": missing,
                "verdict": f"{len(missing)} خطوة مش مشروحة"}
    ordered = positions == sorted(positions)
    return {"ok": ordered, "ordered": ordered,
            "verdict": ("الخطوات مشروحة بترتيبها" if ordered
                        else "الخطوات مشروحة بترتيب مقلوب — رتّب الشرح")}


def contradiction_in_speech(statements) -> dict:
    """كاشف التناقض في الشرح الصوتي (البند ١٤٢٥)."""
    rows = [str(s) for s in (statements or []) if str(s).strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش عبارات للفحص"}
    text = _norm(" ".join(rows))
    hits = [(a, b) for a, b in CONTRADICTION_PAIRS if _norm(a) in text and _norm(b) in text]
    if hits:
        return {"ok": False, "contradictions": hits,
                "verdict": "تناقض: " + "، ".join(f"{a} مع {b}" for a, b in hits)}
    return {"ok": True, "contradictions": [], "verdict": "مفيش تناقض في الشرح"}


def answer_completeness(required_parts, spoken: str) -> dict:
    """مؤشر اكتمال الإجابة الشفهية (البند ١٤٢٧)."""
    parts = [str(p) for p in (required_parts or []) if str(p).strip()]
    said = _norm(spoken)
    if not parts:
        return {"ok": False, "verdict": "مفيش أجزاء مطلوبة"}
    if not said:
        return {"ok": False, "verdict": "مفيش إجابة مسموعة"}
    missing = [p for p in parts if _norm(p) not in said]
    done = round(100.0 * (len(parts) - len(missing)) / len(parts), 1)
    return {"ok": not missing, "done": done, "missing": missing,
            "verdict": (f"الإجابة كاملة ({done:.0f}%)" if not missing
                        else f"ناقص {len(missing)} جزء — اكتمال {done:.0f}%")}


def daleel_explanation(wajh: str, spoken: str) -> dict:
    """مدرب شرح وجه الاستدلال شفهيًا (البند ١٤٣٢)."""
    face = _norm(wajh)
    said = _norm(spoken)
    if not face:
        return {"ok": False, "verdict": "مفيش وجه دلالة محدد"}
    if not said:
        return {"ok": False, "verdict": "مفيش شرح مسموع"}
    words = [w for w in face.split() if len(w) > 3]
    covered = [w for w in words if w in said]
    ratio = round(len(covered) / max(1, len(words)), 2)
    return {"ok": ratio >= 0.6, "ratio": ratio, "covered": covered[:5],
            "verdict": (f"وجه الاستدلال اتشرح ({ratio:.0%})" if ratio >= 0.6
                        else f"وجه الاستدلال ناقص ({ratio:.0%})")}


def usul_rule_explanation(rule: str, required_terms, spoken: str) -> dict:
    """مدرب شرح القاعدة الأصولية بعبارات دقيقة (البند ١٤٣٤)."""
    said = _norm(spoken)
    terms = [str(t) for t in (required_terms or []) if str(t).strip()]
    if not str(rule or "").strip():
        return {"ok": False, "verdict": "مفيش قاعدة محددة"}
    if not terms:
        return {"ok": False, "verdict": "مفيش مصطلحات أصولية مرجعية"}
    missing = [t for t in terms if _norm(t) not in said]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"شرح {rule} بالمصطلحات الدقيقة" if not missing
                        else "مصطلحات ناقصة: " + "، ".join(missing))}


def matn_reading(expected: str, heard: str) -> dict:
    """مراجع الأداء في قراءة المتون: المحافظة على الألفاظ (البند ١٤٣٥)."""
    base = _coverage(expected, heard)
    if not base["ok"]:
        return base
    exp = _norm(expected).split()
    got = _norm(heard).split()
    changed = [f"{b} بدل {a}" for a, b in zip(exp, got) if a != b]
    ok = base["coverage"] >= 0.95 and not changed
    return {"ok": ok, "coverage": base["coverage"], "changed": changed[:5],
            "verdict": ("ألفاظ المتن محفوظة" if ok
                        else f"{len(changed)} لفظ اتغير — المتن لازم يتقرا بلفظه")}


def nahw_evidence_reading(expected: str, heard: str) -> dict:
    """مدرب قراءة الشواهد النحوية بوضوح الحركات (البند ١٤٣٧)."""
    if not str(expected or "").strip() or not str(heard or "").strip():
        return {"ok": False, "verdict": "محتاج الشاهد والمقروء"}
    exp_h = [c for c in str(expected) if c in ("َ", "ُ", "ِ", "ً", "ٌ", "ٍ", "ْ", "ّ")]
    got_h = [c for c in str(heard) if c in ("َ", "ُ", "ِ", "ً", "ٌ", "ٍ", "ْ", "ّ")]
    if not exp_h:
        return {"ok": False, "verdict": "الشاهد مش مضبوط بالحركات — مفيش أساس للمقارنة"}
    if not got_h:
        return {"ok": False, "expected": len(exp_h), "heard": 0,
                "verdict": f"{len(exp_h)} حركة مطلوبة ومفيش حركات مسموعة"}
    diff = abs(len(exp_h) - len(got_h))
    return {"ok": diff == 0, "expected": len(exp_h), "heard": len(got_h),
            "verdict": (f"الحركات مضبوطة ({len(exp_h)})" if diff == 0
                        else f"فرق {diff} حركة — راجع ضبط الشاهد")}
