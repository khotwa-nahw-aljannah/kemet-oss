"""تدريبات النطق والكلام (chatgpt 11، ٣٥ بندًا): همزات، مصطلحات، نبر إنجليزي، ربط صوتي،
سرعة استجابة، وقفات، أرقام، مخارج وصفات الحروف، تنوين وشدة، تسجيل وميكروفون، ومستوى اللهجة.

كل دالة بتقارن اللي اتقال بالمطلوب وبترجّع ملاحظة عربية واحدة قابلة للتنفيذ.
"""
from __future__ import annotations

import re

_HAMZA = {"قطع": ("أ", "إ", "ؤ", "ئ", "ء"), "وصل": ("ا",)}


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def hamza_check(word: str, heard: str) -> dict:
    """١٣٥٣: مدقق نطق الهمزات — قطع مقابل وصل."""
    w, h = _w(word), _w(heard)
    if not w or not h:
        return {"ok": False, "verdict": "محتاج الكلمة والمسموع"}
    kind = "قطع" if w[:1] in _HAMZA["قطع"] else ("وصل" if w[:1] in _HAMZA["وصل"] else None)
    if kind is None:
        return {"ok": False, "verdict": "الكلمة مش بادئة بهمزة"}
    if h == w:
        return {"ok": True, "pass": True, "verdict": f"«{w}» بهمزة {kind} صحيحة"}
    heard_kind = "قطع" if h[:1] in _HAMZA["قطع"] else ("وصل" if h[:1] in _HAMZA["وصل"] else None)
    return {"ok": True, "pass": False, "expected": kind, "heard": heard_kind,
            "verdict": f"«{w}» بهمزة {kind} وانت قلت {heard_kind or 'غير واضح'}"}


def scientific_term_syllables(term: str, spoken: str, syllables=None) -> dict:
    """١٣٥٥: نطق المصطلحات العلمية الطويلة — تقسيم المقاطع."""
    t, s = _w(term), _w(spoken)
    if not t or not s:
        return {"ok": False, "verdict": "محتاج المصطلح والمسموع"}
    parts = [_w(x) for x in (syllables or []) if _w(x)] or ([t] if len(t) < 8 else [])
    if not parts:
        return {"ok": False, "verdict": "محتاج تقسيم المصطلح لمقاطع"}
    return {"ok": True, "pass": s == t, "syllables": parts,
            "verdict": (f"«{t}» اتقال صح" if s == t
                        else f"قسّمها: {' - '.join(parts)} وبطّئ شوية")}


def similar_sounding(first: str, second: str) -> dict:
    """١٣٥٦: الكلمات المتشابهة صوتيًا — لازم جملة توضّح الفرق."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج الكلمتين"}
    if a == b:
        return {"ok": False, "verdict": "الكلمتين متطابقتين — مفيش تدريب"}
    return {"ok": True, "pair": [a, b],
            "drill": f"قول جملة فيها «{a}» وجملة فيها «{b}» عشان الفرق يثبت",
            "verdict": f"تدريب تفريق بين «{a}» و«{b}»"}


def english_stress(word: str, stress_index: int, correct_index: int, syllables=None) -> dict:
    """١٣٥٨: مدرب النبر الإنجليزي — التشديد على المقطع الصح."""
    w = _w(word)
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    try:
        got, want = int(stress_index), int(correct_index)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "رقم المقطع لازم رقم"}
    parts = [_w(x) for x in (syllables or []) if _w(x)]
    if parts and not (1 <= want <= len(parts)):
        return {"ok": False, "verdict": "المقطع الصح بره الكلمة"}
    ok = got == want
    hint = f" («{' - '.join(parts)}»)" if parts else ""
    return {"ok": True, "pass": ok,
            "verdict": (f"النبر على المقطع {want} صح{hint}" if ok
                        else f"النبر على المقطع {want} مش {got}{hint}")}


def linking_words(words, linked: bool, phrase: str = "") -> dict:
    """١٣٦٤: مدرب الربط الصوتي — الكلمات بتوصل مش تتقطع."""
    ws = [_w(x) for x in (words or []) if _w(x)]
    if len(ws) < 2:
        return {"ok": False, "verdict": "محتاج كلمتين على الأقل"}
    p = _w(phrase) or " ".join(ws)
    return {"ok": True, "pass": bool(linked),
            "verdict": (f"«{p}» اتقالت مربوطة صح" if linked
                        else f"اربطها كوحدة: «{p}» بلا وقفة بين الكلمات")}


def response_start(question_end: float, answer_start: float) -> dict:
    """١٣٧٢: محلل سرعة الاستجابة — الزمن من نهاية السؤال لبداية الإجابة."""
    try:
        q, a = float(question_end), float(answer_start)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الطوابع الزمنية لازم أرقام"}
    gap = a - q
    if gap < 0:
        return {"ok": False, "verdict": "بداية الإجابة قبل نهاية السؤال — راجع التسجيل"}
    if gap <= 2:
        return {"ok": True, "gap": round(gap, 1), "pass": True, "verdict": "استجابة سريعة وطبيعية"}
    if gap <= 5:
        return {"ok": True, "gap": round(gap, 1), "pass": True, "verdict": "وقفة تفكير مقبولة"}
    return {"ok": True, "gap": round(gap, 1), "pass": False,
            "verdict": f"وقفت {round(gap, 1)} ثانية قبل ما تبدأ — ده بيضيّع وقت الامتحان"}


def incomplete_sentence(text: str) -> dict:
    """١٣٧٣: مدقق اكتمال الجملة — التوقف المفاجئ."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    ends = t[-1] in ".!؟،:؛"
    words = len(t.split())
    return {"ok": True, "complete": ends and words >= 2, "words": words,
            "verdict": ("الجملة كاملة" if ends and words >= 2
                        else f"الجملة ناقصة ({words} كلمة، آخرها «{t[-1]}») — كمّلها")}


def pause_placement(pauses, boundaries) -> dict:
    """١٣٨٠: مقيم التوقفات المعنوية — الوقف عند حدود المعنى مش في نص الجملة."""
    try:
        ps = [float(p) for p in (pauses or [])]
        bs = [float(b) for b in (boundaries or [])]
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المواقع لازم أرقام"}
    if not ps or not bs:
        return {"ok": False, "verdict": "محتاج الوقفات وحدود المعنى"}
    bad = [p for p in ps if min(abs(p - b) for b in bs) > 0.4]
    return {"ok": not bad, "bad": bad,
            "verdict": (f"{len(bad)} وقفة جوه المعنى — تنقل لحد الجملة" if bad
                        else "كل الوقفات عند حدود المعنى")}


def number_pronunciation(value: str, spoken: str) -> dict:
    """١٣٨١: مدرب نطق الأرقام — أعداد وكسور ووحدات."""
    v, s = _w(value), _w(spoken)
    if not v or not s:
        return {"ok": False, "verdict": "محتاج الرقم والمسموع"}
    norm = lambda x: re.sub(r"[٠-٩]", lambda m: str("٠١٢٣٤٥٦٧٨٩".index(m.group())), x)
    ok = norm(v) == norm(s)
    return {"ok": True, "pass": ok,
            "verdict": (f"{v} اتقال صح" if ok else f"المطلوب {v} وانت قلت {s} — راجع النطق")}


def foreign_terms(term: str, spoken: str) -> dict:
    """١٣٨٤: أسماء العلماء والمركبات والمصطلحات الأجنبية."""
    t, s = _w(term), _w(spoken)
    if not t or not s:
        return {"ok": False, "verdict": "محتاج المصطلح والمسموع"}
    ok = s.lower() == t.lower()
    return {"ok": True, "pass": ok,
            "verdict": (f"«{t}» اتقال صح" if ok
                        else f"«{t}» بيتقال مقطع مقطع: {'-'.join(t.split())}")}


def auto_start_speech(silence_ms: int, threshold_ms: int = 1200) -> dict:
    """١٣٨٦: التقاط بداية الكلام تلقائيًا بدل الضغط اليدوي."""
    try:
        s, t = int(silence_ms), int(threshold_ms)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المدة لازم رقم"}
    if s < 0 or t < 100:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": True, "start": s <= t,
            "verdict": ("الميكروفون بيسجل لوحده" if s <= t
                        else f"لسه بيستنى {s} مللي — قلّل العتبة لـ{t}")}


def edit_before_send(transcript: str, edited: str, allowed: bool = True) -> dict:
    """١٣٨٨: مقاطعة التسجيل بإذن — تعديل الكلام قبل الإرسال."""
    tr, ed = _w(transcript), _w(edited)
    if not tr:
        return {"ok": False, "verdict": "مفيش نص مسجّل"}
    if not allowed:
        return {"ok": True, "edited": False, "verdict": "التعديل قبل الإرسال مش مفعّل"}
    return {"ok": True, "edited": tr != ed, "final": ed or tr,
            "verdict": ("اتعدّل قبل الإرسال" if tr != ed else "اتساب زي ما هو")}


def tone_stability(pitches, spread_limit: float = 0.35) -> dict:
    """١٣٩٧: مؤشر استقرار النبرة — تغيّر كبير بيضعف الوضوح."""
    try:
        ps = [float(p) for p in (pitches or [])]
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "النغمات لازم أرقام"}
    if len(ps) < 3:
        return {"ok": False, "verdict": "محتاج ٣ قياسات على الأقل"}
    if min(ps) <= 0:
        return {"ok": False, "verdict": "قيم النبرة لازم موجبة"}
    spread = (max(ps) - min(ps)) / (sum(ps) / len(ps))
    return {"ok": True, "pass": spread <= spread_limit, "spread": round(spread, 2),
            "verdict": ("النبرة مستقرة" if spread <= spread_limit
                        else f"النبرة بتتغير {round(spread * 100)}% — ثبّت مستواها")}


def letter_traits(letter: str, expected, heard) -> dict:
    """١٤٠٩: مراجع صفات الحروف — التفريق بين الصفات المتقاربة."""
    l = _w(letter)
    ex = [_w(x) for x in (expected or []) if _w(x)]
    hd = [_w(x) for x in (heard or []) if _w(x)]
    if not l or not ex:
        return {"ok": False, "verdict": "محتاج الحرف وصفاته المطلوبة"}
    missing = [x for x in ex if x not in hd]
    return {"ok": not missing, "letter": l, "missing": missing,
            "verdict": (f"صفات «{l}» كلها ظاهرة" if not missing
                        else f"«{l}» ناقصها: {'، '.join(missing)}")}


def attempt_diff(first: str, second: str) -> dict:
    """١٤١٤: اختلاف الأداء بين المحاولات — نفس الكلمة اتغير نطقها."""
    a, b = _w(first), _w(second)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج المحاولتين"}
    return {"ok": True, "same": a == b, "changed": a != b,
            "verdict": ("نفس النطق في المحاولتين" if a == b
                        else f"النطق اتغير: «{a}» → «{b}» — ثبّت الصح")}


def letter_context(letter: str, neighbors, clarity: float) -> dict:
    """١٤١٦: مخارج الحروف حسب السياق — وضوح الحرف بيتأثر باللي حواليه."""
    l = _w(letter)
    ns = [_w(n) for n in (neighbors or []) if _w(n)]
    if not l:
        return {"ok": False, "verdict": "محتاج الحرف"}
    try:
        c = float(clarity)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الوضوح لازم رقم"}
    if not 0 <= c <= 1:
        return {"ok": False, "verdict": "الوضوح بين ٠ و١"}
    hard = [n for n in ns if n in ("ق", "ط", "ظ", "ض", "ص")]
    return {"ok": True, "pass": c >= 0.7, "hard_neighbors": hard,
            "verdict": (f"«{l}» واضح في سياقه" if c >= 0.7
                        else f"«{l}» ضاع وسط {hard or ns} — افصل بينهم شوية")}


def chemical_symbol_read(symbol: str, spoken: str) -> dict:
    """١٤٢١: نطق الرموز والصيغ الكيميائية شفهيًا."""
    s, p = _w(symbol), _w(spoken)
    if not s or not p:
        return {"ok": False, "verdict": "محتاج الرمز والمسموع"}
    ok = p.replace(" ", "") == s.replace(" ", "")
    return {"ok": True, "pass": ok,
            "verdict": (f"«{s}» اتقرأ صح" if ok
                        else f"«{s}» بيتقرأ حرف حرف أو بالاسم: راجع قراءته")}


def one_minute_answer(text: str, seconds: float) -> dict:
    """١٤٢٨: مدرب الإجابة في دقيقة — تركيز بلا حشو."""
    t = _w(text)
    try:
        s = float(seconds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الزمن لازم رقم"}
    if not t:
        return {"ok": False, "verdict": "مفيش إجابة"}
    if s > 75:
        return {"ok": True, "pass": False, "seconds": s,
                "verdict": f"الإجابة خدت {round(s)} ثانية — اقصرها لـ٣ نقاط"}
    return {"ok": True, "pass": True, "seconds": s, "verdict": "الإجابة جوه الدقيقة"}


def rephrase_not_repeat(sentences) -> dict:
    """١٤٢٩: إعادة الصياغة المنطوقة — مش تكرار نفس الجملة."""
    ss = [_w(s) for s in (sentences or []) if _w(s)]
    if len(ss) < 2:
        return {"ok": False, "verdict": "محتاج جملتين على الأقل"}
    dup = len(ss) != len(set(ss))
    return {"ok": not dup, "duplicate": dup,
            "verdict": ("فيه جملة مكررة حرفيًا — أعد صياغتها" if dup
                        else "الصياغة اتغيرت فعلًا")}


def audio_independence(hints_used: int, limit: int = 1) -> dict:
    """١٤٣١: استقلال الإجابة الصوتية — تلميحات متكررة معناها مش متحفظ."""
    try:
        h, l = int(hints_used), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد التلميحات لازم رقم"}
    if h < 0 or l < 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return {"ok": True, "pass": h <= l, "hints": h,
            "verdict": (f"{h} تلميح — مقبول" if h <= l
                        else f"{h} تلميح في إجابة واحدة — أعد التسميع بلا مساعدة")}


def riwayah_pronunciation(word: str, variant: str, allowed=None) -> dict:
    """١٤٣٦: نطق ألفاظ الروايات المتقاربة."""
    w, v = _w(word), _w(variant)
    al = {_w(x) for x in (allowed or []) if _w(x)} or {w}
    if not w or not v:
        return {"ok": False, "verdict": "محتاج اللفظ والرواية"}
    return {"ok": v in al, "word": w, "variant": v, "allowed": sorted(al),
            "verdict": (f"«{v}» لفظ معتمد" if v in al
                        else f"«{v}» مش من ألفاظ الرواية — المعتمد: {'، '.join(sorted(al))}")}


def historical_names(names, spoken) -> dict:
    """١٤٣٩: قراءة النص التاريخي — أسماء وأحداث."""
    ns = [_w(n) for n in (names or []) if _w(n)]
    sp = {_w(s) for s in (spoken or []) if _w(s)}
    if not ns:
        return {"ok": False, "verdict": "محتاج الأسماء"}
    missing = [n for n in ns if n not in sp]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"{len(missing)} اسم اتقال غلط أو اتنسي" if missing
                        else "كل الأسماء اتقالت صح")}


def whisper_clarity(volume_db: float, floor_db: float = -45) -> dict:
    """١٤٤٢: وضوح الهمس — الكلام المنخفض بيتعرّف عليه أصعب."""
    try:
        v, f = float(volume_db), float(floor_db)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المستوى لازم رقم"}
    return {"ok": True, "pass": v >= f, "volume": v,
            "verdict": ("المستوى مسموع" if v >= f
                        else f"الصوت {v} ديسيبل — واطي عن {f}، قرّب الميكروفون")}


def multisyllable_order(syllables, spoken: str) -> dict:
    """١٤٤٤: الكلمات متعددة المقاطع — ترتيب المقاطع."""
    sy = [_w(s) for s in (syllables or []) if _w(s)]
    sp = _w(spoken)
    if len(sy) < 2 or not sp:
        return {"ok": False, "verdict": "محتاج المقاطع والمسموع"}
    ok = sp.replace(" ", "") == "".join(sy)
    return {"ok": True, "pass": ok, "syllables": sy,
            "verdict": (f"{len(sy)} مقطع بترتيبهم" if ok
                        else f"الترتيب الصح: {' - '.join(sy)}")}


def tanween_clarity(word: str, marked: bool) -> dict:
    """١٤٤٥: نطق التنوين — وضوحه في القراءة."""
    w = _w(word)
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    return {"ok": True, "pass": bool(marked),
            "verdict": (f"التنوين في «{w}» واضح" if marked
                        else f"التنوين في «{w}» مش مسموع — أظهره في الآخر")}


def shadda_clarity(word: str, marked: bool) -> dict:
    """١٤٤٦: نطق الشدة — الحرف المشدد لازم يتضعّف."""
    w = _w(word)
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    return {"ok": True, "pass": bool(marked),
            "verdict": (f"الشدة في «{w}» ظاهرة" if marked
                        else f"«{w}» فيها شدة مش ظاهرة — اضغط على الحرف")}


def pronunciation_retention(results, gap_days: int = 3) -> dict:
    """١٤٦٠: الاحتفاظ بالنطق — بعد فترة التدريب راجع قبل ما ينسى."""
    rs = [r for r in (results or []) if isinstance(r, dict)]
    if not rs:
        return {"ok": False, "verdict": "مفيش نتائج"}
    try:
        g = int(gap_days)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأيام لازم رقم"}
    last = rs[-1]
    ok = bool(last.get("correct"))
    return {"ok": True, "pass": ok, "gap_days": g,
            "verdict": ("النطق ثبت بعد الفترة" if ok
                        else f"النطق اتنسي بعد {g} أيام — راجع كل يومين")}


def spoken_instructions(text: str, heard_steps, expected_steps) -> dict:
    """١٤٦٢: فهم التعليمات المنطوقة — الخطوات اللي اتسمعت فعلًا."""
    t = _w(text)
    hs = [_w(s) for s in (heard_steps or []) if _w(s)]
    es = [_w(s) for s in (expected_steps or []) if _w(s)]
    if not t or not es:
        return {"ok": False, "verdict": "محتاج التعليمات وخطواتها"}
    missing = [s for s in es if s not in hs]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"{len(missing)} خطوة ضاعت من التعليمات — تعاد ببطء" if missing
                        else f"كل الخطوات ({len(es)}) اتسمعت")}


def split_by_meaning(segment_ends, sentence_ends) -> dict:
    """١٤٦٦: تجزئة التسجيل حسب المعنى — التقسيم عند نهاية الجملة."""
    try:
        se = [float(x) for x in (segment_ends or [])]
        sn = [float(x) for x in (sentence_ends or [])]
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المواقع لازم أرقام"}
    if not se or not sn:
        return {"ok": False, "verdict": "محتاج حدود المقاطع ونهايات الجمل"}
    bad = [x for x in se if min(abs(x - y) for y in sn) > 0.4]
    return {"ok": not bad, "bad": bad,
            "verdict": (f"{len(bad)} مقطع اتقطع في نص جملة" if bad
                        else "كل المقاطع بتقف عند نهاية جملة")}


def speech_over_music(snr_db: float, need_db: float = 15) -> dict:
    """١٤٦٩: الكلام مع صوت خلفي — نسبة الكلام للموسيقى."""
    try:
        s, n = float(snr_db), float(need_db)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "النسبة لازم رقم"}
    return {"ok": True, "pass": s >= n, "snr": s,
            "verdict": ("الكلام غالب على الخلفية" if s >= n
                        else f"الخلفية عالية ({s} ديسيبل) — سجّل في مكان أهدى")}


def mic_choice(settings: dict) -> dict:
    """١٤٧٠: اختيار ميكروفون مناسب — سبب ضعف التسجيل من الإعدادات."""
    if not isinstance(settings, dict) or not settings:
        return {"ok": False, "verdict": "محتاج إعدادات الإدخال"}
    problems = []
    if settings.get("muted"):
        problems.append("الميكروفون مكتوم")
    if str(settings.get("device") or "").strip() in ("", "افتراضي"):
        problems.append("الجهاز الافتراضي مش مضمون")
    if float(settings.get("gain") or 1) < 0.5:
        problems.append("مستوى الإدخال واطي")
    return {"ok": True, "pass": not problems, "problems": problems,
            "verdict": ("إعدادات الإدخال سليمة" if not problems else "، ".join(problems))}


def signal_clip(peak_db: float, clip_db: float = -3) -> dict:
    """١٤٧١: تشبع الإشارة — الصوت العالي بيشوّه الكلام."""
    try:
        p, c = float(peak_db), float(clip_db)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المستوى لازم رقم"}
    return {"ok": True, "pass": p <= c, "peak": p,
            "verdict": ("مفيش تشبع" if p <= c
                        else f"الذروة {p} ديسيبل — قرّب الميكروفون شوية")}


def low_level(avg_db: float, floor_db: float = -40) -> dict:
    """١٤٧٢: انخفاض مستوى الإشارة."""
    try:
        a, f = float(avg_db), float(floor_db)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المستوى لازم رقم"}
    return {"ok": True, "pass": a >= f, "avg": a,
            "verdict": ("المستوى مناسب" if a >= f
                        else f"المتوسط {a} ديسيبل — واطي، ارفع مستوى الإدخال")}


def speed_vs_clarity(wpm: float, accuracy: float, min_accuracy: float = 0.85) -> dict:
    """١٤٧٤: أثر السرعة على الوضوح."""
    try:
        w, a, m = float(wpm), float(accuracy), float(min_accuracy)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "القيم لازم أرقام"}
    if w <= 0 or not 0 <= a <= 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    ok = a >= m
    return {"ok": True, "pass": ok, "wpm": w, "accuracy": a,
            "verdict": (f"السرعة {round(w)} كلمة/دقيقة والوضوح كويس" if ok
                        else f"السرعة {round(w)} كلمة/دقيقة بتقلل الوضوح ({round(a * 100)}%) — بطّئ")}


def dialect_level(request_kind: str) -> dict:
    """١٤٩١: مستوى اللغة المناسب — شرح عامي ولا إجابة فصحى؟"""
    k = _w(request_kind)
    if k not in ("شرح", "إجابة امتحان", "سؤال عادي"):
        return {"ok": False, "kinds": ["شرح", "إجابة امتحان", "سؤال عادي"],
                "verdict": "نوع الطلب غير معروف"}
    level = {"شرح": "عامي مبسّط", "إجابة امتحان": "فصحى", "سؤال عادي": "فصحى مبسّطة"}[k]
    return {"ok": True, "kind": k, "level": level,
            "verdict": f"{k}: المستوى {level}"}
