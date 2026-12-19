"""تقييم النطق والقراءة: الحروف المتداخلة، وضوح المخارج، الحركات القصيرة، أواخر الكلمات،
سقوط الحروف، المد، قاموس النطق الأزهري، نهايات الكلمات الإنجليزية، الأصوات المتقاربة،
الاستجابة المنطوقة، موضع الخطأ الصوتي، صلاحية التسجيل، قابلية الفهم، وتطابق الصوت والنص.

بنود دفعة ١١ chatgpt (high): ١٣٤٨–١٣٧٠.
"""
from __future__ import annotations

import re

CONFUSABLE = (("س", "ص"), ("ت", "ط"), ("ذ", "ظ"), ("ح", "ه"), ("ق", "ك"),
              ("ض", "د"), ("ث", "س"), ("ز", "ذ"))

HARAKAT = ("َ", "ُ", "ِ", "ً", "ٌ", "ٍ", "ْ", "ّ")

MADD_LETTERS = ("ا", "و", "ي")

MIN_RECORDING_SEC = 1.0
MAX_NOISE = 0.35


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def detect_confusion(expected: str, heard: str) -> dict:
    """كشف الحروف المتداخلة بين المقروء والمطلوب (البند ١٣٤٨)."""
    exp, got = _norm(expected), _norm(heard)
    if not exp or not got:
        return {"ok": False, "verdict": "محتاج النص المطلوب والمقروء"}
    if exp == got:
        return {"ok": True, "confusions": [], "verdict": "مفيش تداخل بين الحروف"}
    found = []
    for a, b in CONFUSABLE:
        if (a in exp and b in got and a not in got) or (b in exp and a in got and b not in got):
            found.append(f"{a}/{b}")
    if not found:
        return {"ok": True, "confusions": [],
                "verdict": "الفرق مش من الحروف المتقاربة — راجع الكلمة نفسها"}
    return {"ok": False, "confusions": found,
            "verdict": "تداخل حروف متقاربة: " + "، ".join(found)}


def articulation_clarity(letters) -> dict:
    """محلل وضوح المخارج لكل حرف على حدة (البند ١٣٤٩)."""
    rows = [l for l in (letters or []) if str(l.get("letter") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش حروف مقاسة"}
    scored = []
    for r in rows:
        clarity = float(r.get("clarity", 0))
        scored.append({"letter": str(r["letter"]), "clarity": round(clarity, 2)})
    weak = [s for s in scored if s["clarity"] < 0.6]
    avg = round(sum(s["clarity"] for s in scored) / len(scored), 2)
    return {"ok": True, "average": avg, "weak": weak, "letters": scored,
            "verdict": (f"وضوح متوسط {avg:.0%} — أضعف حروف: "
                        + "، ".join(s["letter"] for s in weak) if weak
                        else f"وضوح متوسط {avg:.0%} — كل الحروف واضحة")}


def short_vowels(expected: str, heard: str) -> dict:
    """كاشف الحركات القصيرة: مطلوبة ومسموعة (البند ١٣٥٠)."""
    exp, got = str(expected or ""), str(heard or "")
    if not exp.strip() or not got.strip():
        return {"ok": False, "verdict": "محتاج النص المطلوب والمقروء"}
    exp_h = [c for c in exp if c in HARAKAT]
    got_h = [c for c in got if c in HARAKAT]
    if not exp_h:
        return {"ok": False, "verdict": "النص المطلوب مش مضبوط بالحركات — مفيش أساس للمقارنة"}
    if not got_h:
        return {"ok": False, "missing": len(exp_h),
                "verdict": f"مفيش حركات مسموعة — {len(exp_h)} حركة مطلوبة ضاعت"}
    diff = abs(len(exp_h) - len(got_h))
    return {"ok": diff == 0, "expected": len(exp_h), "heard": len(got_h), "diff": diff,
            "verdict": (f"الحركات مضبوطة ({len(exp_h)})" if diff == 0
                        else f"فرق {diff} حركة بين المطلوب والمسموع")}


def word_endings(expected: str, heard: str) -> dict:
    """مراجع أواخر الكلمات وأثرها على الإعراب (البند ١٣٥١)."""
    exp = _norm(expected).split()
    got = _norm(heard).split()
    if not exp or not got:
        return {"ok": False, "verdict": "محتاج النصين"}
    bad = []
    for a, b in zip(exp, got):
        if a != b and a[:-1] == b[:-1]:
            bad.append({"expected": a, "heard": b})
    if bad:
        return {"ok": False, "endings": bad,
                "verdict": f"{len(bad)} كلمة اتغير آخرها — ده بيأثر على الإعراب"}
    return {"ok": True, "endings": [], "verdict": "أواخر الكلمات زي المطلوب"}


def dropped_letters(expected: str, heard: str) -> dict:
    """كاشف سقوط الحروف أثناء القراءة السريعة (البند ١٣٥٢)."""
    exp, got = _norm(expected), _norm(heard)
    if not exp or not got:
        return {"ok": False, "verdict": "محتاج النصين"}
    missing = [c for c in exp if c not in got]
    if not missing:
        return {"ok": True, "missing": [], "verdict": "مفيش حرف ساقط"}
    return {"ok": False, "missing": sorted(set(missing)),
            "verdict": "حروف ساقطة: " + " ".join(sorted(set(missing)))}


def madd_check(expected: str, heard: str) -> dict:
    """محلل المد: التمييز بين المد والحركة القصيرة (البند ١٣٥٤)."""
    exp, got = _norm(expected), _norm(heard)
    if not exp or not got:
        return {"ok": False, "verdict": "محتاج النصين"}
    exp_m = sum(1 for c in exp if c in MADD_LETTERS)
    got_m = sum(1 for c in got if c in MADD_LETTERS)
    if exp_m == 0:
        return {"ok": False, "verdict": "النص المطلوب مفيهوش مد — مفيش قياس"}
    if got_m < exp_m:
        return {"ok": False, "expected": exp_m, "heard": got_m,
                "verdict": f"مد ناقص: {exp_m} مطلوب و{got_m} مسموع — الحركة اتحسبت قصيرة"}
    return {"ok": True, "expected": exp_m, "heard": got_m, "verdict": "المد مضبوط"}


def pronunciation_entry(term: str, bank) -> dict:
    """قاموس النطق الأزهري الموحد للمصطلحات (البند ١٣٥٧)."""
    key = _norm(term)
    if not key:
        return {"ok": False, "verdict": "مفيش مصطلح"}
    for row in bank or []:
        if _norm(row.get("term", "")) == key:
            if not str(row.get("pronunciation") or "").strip():
                return {"ok": False, "blocked": True,
                        "verdict": "المصطلح موجود بس نطقه مش مخزون — مفيش اختراع"}
            return {"ok": True, "term": row["term"],
                    "pronunciation": row["pronunciation"],
                    "verdict": f"النطق المعتمد: {row['pronunciation']}"}
    return {"ok": False, "blocked": True,
            "verdict": f"«{term}» مش في قاموس النطق — مفيش نطق مرجعي"}


def english_ending(word: str) -> dict:
    """مدقق نهايات الكلمات الإنجليزية -ed و-s (البند ١٣٦٠)."""
    w = str(word or "").strip().lower()
    if len(w) < 3:
        return {"ok": False, "verdict": "محتاج كلمة إنجليزية"}
    if w.endswith("ed"):
        base = w[:-2] or w[:-1]
        if base.endswith(("t", "d")):
            sound = "/ɪd/"
        elif base.endswith(("p", "k", "f", "s", "ʃ", "tʃ", "θ")):
            sound = "/t/"
        else:
            sound = "/d/"
        return {"ok": True, "ending": "ed", "sound": sound,
                "verdict": f"{w}: نهاية ed بتتنطق {sound}"}
    if w.endswith("s"):
        if w.endswith(("ses", "zes", "shes", "ches", "xes", "ges", "ces")):
            sound = "/ɪz/"
        elif w.endswith(("ps", "ks", "ts", "fs", "ths")):
            sound = "/s/"
        else:
            sound = "/z/"
        return {"ok": True, "ending": "s", "sound": sound,
                "verdict": f"{w}: نهاية s بتتنطق {sound}"}
    return {"ok": False, "verdict": f"{w}: مفيش نهاية ed أو s"}


def english_confusable(a: str, b: str) -> dict:
    """مدرب الأصوات الإنجليزية المتقاربة (البند ١٣٦٢)."""
    pairs = (("v", "f"), ("p", "b"), ("th", "s"), ("th", "z"), ("t", "d"))
    x, y = str(a or "").lower(), str(b or "").lower()
    if not x or not y:
        return {"ok": False, "verdict": "محتاج كلمتين"}
    if x == y:
        return {"ok": False, "verdict": "الكلمتين واحد — مفيش تدريب"}
    hit = []
    for p, q in pairs:
        if len(p) == len(q):
            if any(a == p and b == q for a, b in zip(x, y)) or \
               any(a == q and b == p for a, b in zip(x, y)):
                hit.append((p, q))
        elif (p in x and q in y) or (q in x and p in y):
            hit.append((p, q))
    if not hit:
        return {"ok": True, "pairs": [],
                "verdict": "مفيش صوتين متقاربين بين الكلمتين"}
    notes = [f"{p} مش {q}" for p, q in hit]
    return {"ok": True, "pairs": hit, "verdict": "الفرق: " + "، ".join(notes)}


def spoken_response(transcript: str, key_points) -> dict:
    """تقييم الاستجابة المنطوقة بتغطية النقاط المطلوبة (البند ١٣٦٥)."""
    said = _norm(transcript)
    points = [str(p) for p in (key_points or []) if str(p).strip()]
    if not said:
        return {"ok": False, "verdict": "مفيش كلام مسموع"}
    if not points:
        return {"ok": False, "verdict": "مفيش نقاط مطلوبة للتقييم"}
    covered = [p for p in points if _norm(p) and _norm(p) in said]
    missing = [p for p in points if p not in covered]
    score = round(100.0 * len(covered) / len(points), 1)
    return {"ok": not missing, "score": score, "covered": covered, "missing": missing,
            "verdict": (f"غطيت {len(covered)} من {len(points)} نقطة ({score}%)"
                        if missing else "غطيت كل النقاط المطلوبة")}


def locate_error(expected: str, heard: str) -> dict:
    """تحديد موضع الخطأ الصوتي داخل الجملة (البند ١٣٦٧)."""
    exp = _norm(expected).split()
    got = _norm(heard).split()
    if not exp or not got:
        return {"ok": False, "verdict": "محتاج النصين"}
    for i, (a, b) in enumerate(zip(exp, got)):
        if a != b:
            return {"ok": True, "position": i + 1, "expected": a, "heard": b,
                    "verdict": f"أول اختلاف عند الكلمة {i + 1}: «{b}» بدل «{a}»"}
    if len(exp) != len(got):
        return {"ok": True, "position": min(len(exp), len(got)) + 1,
                "expected": exp[min(len(exp), len(got)):],
                "heard": got[min(len(exp), len(got)):],
                "verdict": "في كلمات زيادة أو ناقصة في الآخر"}
    return {"ok": True, "position": None, "verdict": "مفيش اختلاف بين النصين"}


def recording_validity(meta: dict) -> dict:
    """كاشف التسجيل غير الصالح: ممنوع تقييم على تسجيل سيئ (البند ١٣٦٨)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات تسجيل"}
    seconds = float(meta.get("seconds", 0))
    noise = float(meta.get("noise", 0))
    problems = []
    if seconds < MIN_RECORDING_SEC:
        problems.append("التسجيل قصير جدًا")
    if noise > MAX_NOISE:
        problems.append("الضجيج عالي")
    if not meta.get("speech_detected", True):
        problems.append("مفيش كلام مسموع")
    if problems:
        return {"ok": False, "valid": False, "problems": problems,
                "verdict": "مش هقيّم التسجيل: " + "، ".join(problems)}
    return {"ok": True, "valid": True, "verdict": "التسجيل صالح للتقييم"}


def intelligibility(confidence) -> dict:
    """مقدر قابلية الفهم من ثقة التعرف على الكلمات (البند ١٣٦٩)."""
    rows = [float(c) for c in (confidence or [])]
    if not rows:
        return {"ok": False, "verdict": "مفيش ثقة كلمات"}
    avg = round(sum(rows) / len(rows), 2)
    low = [i + 1 for i, c in enumerate(rows) if c < 0.5]
    if avg >= 0.85:
        band = "مفهوم بوضوح"
    elif avg >= 0.65:
        band = "مفهوم مع بعض الكلمات غير الواضحة"
    else:
        band = "صعب الفهم — يحتاج إعادة"
    return {"ok": True, "average": avg, "band": band, "unclear_positions": low,
            "verdict": f"قابلية الفهم {avg:.0%} — {band}"}


def audio_text_match(expected: str, transcript: str, threshold: float = 0.8) -> dict:
    """مدقق تطابق الصوت والنص المطلوب (البند ١٣٧٠)."""
    exp = _norm(expected).split()
    got = _norm(transcript).split()
    if not exp or not got:
        return {"ok": False, "verdict": "محتاج النصين"}
    matched = sum(1 for a, b in zip(exp, got) if a == b)
    ratio = round(matched / max(len(exp), len(got)), 2)
    if ratio >= float(threshold):
        return {"ok": True, "ratio": ratio, "verdict": f"تطابق {ratio:.0%} — مطابق للمطلوب"}
    return {"ok": False, "ratio": ratio,
            "verdict": f"تطابق {ratio:.0%} — أقل من الحد {float(threshold):.0%}"}
