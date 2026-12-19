"""جودة بنك الأسئلة (chatgpt 09، ٣٨ بندًا): فحوصات على الأسئلة والبنوك قبل النشر.

كل فحص بيرجّع `pass` (نجح/فشل) و`verdict` بالعربي، ولو المدخل ناقص بيرجّع `ok: False`
بدل ما يخمّن. الغرض: يمنع أسئلة بتكشف إجابتها، أو مش متوازنة، أو مكررة، أو وقتها مش مناسب.
"""
from __future__ import annotations

import re

_TYPES = {"اختيارات": 60, "صح وخطأ": 30, "مسألة": 180, "مقالي": 600, "ترتيب": 120}


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def _res(passed: bool, good: str, bad: str, **extra) -> dict:
    return {"ok": True, "pass": bool(passed), "verdict": good if passed else bad, **extra}


def gap_log(paragraphs, asked) -> dict:
    """١٠٦١: سجل الفجوة المؤقتة — فقرات اتعدت بلا سؤال لازم تتسجل مش تنسى."""
    ps = [_w(p) for p in (paragraphs or []) if _w(p)]
    qs = {_w(q) for q in (asked or [])}
    if not ps:
        return {"ok": False, "verdict": "مفيش فقرات"}
    missing = [p for p in ps if p not in qs]
    return _res(not missing, "كل فقرة ليها سؤال", f"{len(missing)} فقرة بلا سؤال — مسجّلة",
                missing=missing)


def book_examples_coverage(examples, used) -> dict:
    """١٠٦٥: توزيع أمثلة الكتاب — أمثلة المؤلف ما تتهملش."""
    ex = [_w(e) for e in (examples or []) if _w(e)]
    us = {_w(u) for u in (used or [])}
    if not ex:
        return {"ok": False, "verdict": "مفيش أمثلة في المصدر"}
    missing = [e for e in ex if e not in us]
    return _res(not missing, "كل أمثلة الكتاب مستخدمة",
                f"{len(missing)} مثال من الكتاب مش مستخدم", missing=missing)


def margin_notes_used(notes, used) -> dict:
    """١٠٦٨: كاشف الأسئلة المحصورة في الهامش — الحواشي العلمية ما تتنسيش."""
    ns = [_w(n) for n in (notes or []) if _w(n)]
    us = {_w(u) for u in (used or [])}
    if not ns:
        return {"ok": True, "pass": True, "unused": [], "verdict": "مفيش حواشي"}
    unused = [n for n in ns if n not in us]
    return _res(not unused, "الحواشي مغطاة", f"{len(unused)} حاشية بلا سؤال", unused=unused)


def pronoun_reference(text, candidates) -> dict:
    """١٠٧٣: مراجع مرجع الضمير — ضمير بيرجع لأكتر من اسم = سؤال غامض."""
    t = _w(text)
    cs = [_w(c) for c in (candidates or []) if _w(c)]
    if not t:
        return {"ok": False, "verdict": "مفيش نص"}
    found = [c for c in cs if c in t]
    if not found:
        return {"ok": False, "verdict": "مفيش مرشح للضمير في النص"}
    return _res(len(found) == 1, f"الضمير بيرجع لـ{found[0]}",
                f"الضمير محتمل يرجع لـ{len(found)} أسماء — لازم توضيح", candidates=found)


def answer_position_pattern(positions) -> dict:
    """١٠٧٦: فاحص نمط مواقع الإجابة — الصحيحة ما تتكررش في نفس الموقع."""
    ps = [int(p) for p in (positions or [])]
    if len(ps) < 10:
        return {"ok": False, "verdict": "أقل من ١٠ أسئلة — النمط مش مقيس"}
    counts = {}
    for p in ps:
        counts[p] = counts.get(p, 0) + 1
    top_pos, top = max(counts.items(), key=lambda kv: kv[1])
    share = top / len(ps)
    return _res(share <= 0.6, "توزيع المواقع متوازن",
                f"الموقع {top_pos} فيه {round(share * 100)}% من الإجابات", share=round(share, 2))


_GENDER = {"مذكر": ("الذي", "هذا", "هو", "فاعل"), "مؤنث": ("التي", "هذه", "هي", "فاعلة")}


def grammatical_leak(question, options) -> dict:
    """١٠٧٧: كاشف القرائن النحوية — صياغة السؤال ما تكشفش جنس الإجابة."""
    q = _w(question)
    opts = [_w(o) for o in (options or []) if _w(o)]
    if not q or len(opts) < 2:
        return {"ok": False, "verdict": "محتاج سؤال واختيارين على الأقل"}
    marker = None
    for gender, words in _GENDER.items():
        if any(re.search(r"(?<![\u0621-\u064a])" + w + r"(?![\u0621-\u064a])", q) for w in words):
            marker = gender
            break
    if marker is None:
        return {"ok": True, "pass": True, "verdict": "السؤال مش كاشف جنس الإجابة"}
    genders = {"مؤنث" if o.endswith("ة") else "مذكر" for o in opts}
    mixed = len(genders) > 1
    return _res(not mixed, "كل الاختيارات على نفس الصيغة",
                f"السؤال بمؤشر «{marker}» والاختيارات مختلطة — السؤال بيكشف الإجابة",
                marker=marker)


def ordered_answer_needs_order(steps, says_order: bool) -> dict:
    """١١٠٢: مراجع ترتيب الإجابة النموذجية — إجابة مترتبة لازم تقول الترتيب."""
    ss = [_w(s) for s in (steps or []) if _w(s)]
    if not ss:
        return {"ok": False, "verdict": "مفيش خطوات"}
    if len(ss) == 1:
        return {"ok": True, "pass": True, "verdict": "خطوة واحدة — مفيش ترتيب مطلوب"}
    return _res(says_order, "الترتيب مذكور في السؤال",
                f"{len(ss)} خطوات والسؤال مش بيطلب ترتيب")


def chronology_question(dates, disputed: bool = False) -> dict:
    """١١٠٥: مراجع الترتيب الزمني — تواريخ متقاربة أو متنازع عليها = سؤال مش عادل."""
    ds = [int(d) for d in (dates or [])]
    if len(ds) < 2:
        return {"ok": False, "verdict": "محتاج تاريخين على الأقل"}
    gap = min(abs(a - b) for i, a in enumerate(ds) for b in ds[i + 1:])
    if disputed:
        return {"ok": True, "pass": False, "verdict": "التواريخ متنازع عليها — السؤال مش عادل"}
    return _res(gap >= 2, "التواريخ متباعدة كفاية",
                f"أقرب تاريخين بينهم {gap} سنة — الترتيب مش واضح", gap=gap)


def self_revealing(question, answer_terms) -> dict:
    """١١٠٦: مقياس استقلال الصياغة — السؤال ما يحتويش إجابته."""
    q = _w(question)
    terms = [_w(t) for t in (answer_terms or []) if _w(t)]
    if not q or not terms:
        return {"ok": False, "verdict": "محتاج السؤال وحدود الإجابة"}
    leaked = [t for t in terms if t in q]
    return _res(not leaked, "السؤال مستقل عن إجابته",
                f"السؤال فيه {len(leaked)} لفظ من الإجابة", leaked=leaked)


def balanced_comparison(side_a, side_b) -> dict:
    """١١٠٨: فاحص توازن أطراف السؤال — مقارنة بطرف واحد بيانات = مش عادلة."""
    a = [x for x in (side_a or []) if x not in (None, "")]
    b = [x for x in (side_b or []) if x not in (None, "")]
    return _res(bool(a) and bool(b) and abs(len(a) - len(b)) <= max(1, len(a)),
                "الطرفين ليهم بيانات",
                "طرف ناقص البيانات — السؤال مش متوازن", a=len(a), b=len(b))


def disguised_easy(text_length: int, facts_needed: int) -> dict:
    """١١١٥: كاشف السؤال السهل المتنكر — طول النص مش صعوبة."""
    try:
        n, f = int(text_length), int(facts_needed)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الطول وعدد المعطيات لازم أرقام"}
    if n < 0 or f < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return _res(not (n > 300 and f <= 1), "الصعوبة مناسبة للنص",
                "نص طويل ومعلومة واحدة مباشرة — سهل متنكر", facts=f)


def time_fit(question_type: str, seconds: int) -> dict:
    """١١١٦: مقياس زمن الاستجابة الطبيعي — وقت مناسب لنوع السؤال."""
    t = _w(question_type)
    if t not in _TYPES:
        return {"ok": False, "types": list(_TYPES), "verdict": "نوع سؤال غير معروف"}
    try:
        s = int(seconds)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الوقت لازم رقم"}
    if s <= 0:
        return {"ok": False, "verdict": "الوقت لازم موجب"}
    ref = _TYPES[t]
    if s < ref * 0.5:
        return {"ok": True, "pass": False, "ref": ref,
                "verdict": f"{s} ثانية أقل من نصيب {t} ({ref}) — الوقت مش واقعي"}
    if s > ref * 3:
        return {"ok": True, "pass": False, "ref": ref,
                "verdict": f"{s} ثانية أطول بكتير من {ref} — الوقت مبالغ"}
    return {"ok": True, "pass": True, "ref": ref, "verdict": f"الوقت مناسب لـ{t}"}


def guessing_rate(options: int, correct: int, attempts: int) -> dict:
    """١١١٧: مؤشر التخمين الناجح — نسبة صح أعلى بكتير من الصدفة = سؤال ضعيف."""
    try:
        o, c, n = int(options), int(correct), int(attempts)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المدخلات لازم أرقام"}
    if o < 2 or n < 1 or c < 0:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    if n < 10:
        return {"ok": True, "pass": None, "verdict": "أقل من ١٠ محاولات — المؤشر مش محسوب"}
    chance = 1 / o
    rate = c / n
    return _res(rate <= chance + 0.2, "النسبة قريبة من الطبيعي",
                f"نسبة الصح {round(rate * 100)}% مقابل صدفة {round(chance * 100)}% — تخمين",
                rate=round(rate, 2), chance=round(chance, 2))


def weak_distractor(option: str, chosen_rate: float, attempts: int = 30) -> dict:
    """١١١٨: كاشف المشتت غير الجاذب — خيار محدش اختاره مش بيقيس حاجة."""
    o = _w(option)
    if not o:
        return {"ok": False, "verdict": "محتاج الخيار"}
    try:
        r, n = float(chosen_rate), int(attempts)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "نسبة الاختيار لازم رقم"}
    if n < 20:
        return {"ok": True, "pass": None, "verdict": "عينة صغيرة — الحكم مش موثوق"}
    return _res(r > 0, "المشتت بيجذب بعض الطلاب",
                f"المشتت «{o}» محدش اختاره من {n} — بلا قيمة", rate=r)


def difficulty_stability(monthly_rates) -> dict:
    """١١٢٠: كاشف الصعوبة الموسمية — نفس السؤال بيتغير حسب وقت العرض."""
    rs = [float(r) for r in (monthly_rates or [])]
    if len(rs) < 2:
        return {"ok": False, "verdict": "محتاج شهرين على الأقل"}
    if any(r < 0 or r > 1 for r in rs):
        return {"ok": False, "verdict": "النسب بين ٠ و١"}
    spread = max(rs) - min(rs)
    return _res(spread <= 0.25, "الصعوبة مستقرة",
                f"فرق {round(spread * 100)}% بين الشهور — صعوبة موسمية", spread=round(spread, 2))


def difficulty_time_conflict(label: str, avg_seconds: float, class_avg: float) -> dict:
    """١١٢٥: كاشف التناقض بين الصعوبة والوقت — «صعب» وبيتحل بسرعة = تصنيف غلط."""
    l = _w(label)
    if not l:
        return {"ok": False, "verdict": "محتاج التصنيف"}
    try:
        a, c = float(avg_seconds), float(class_avg)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأوقات لازم أرقام"}
    if a <= 0 or c <= 0:
        return {"ok": False, "verdict": "الأوقات لازم موجبة"}
    if "صعب" in l and a < c * 0.7:
        return {"ok": True, "pass": False,
                "verdict": f"مصنّف {l} وبيتحل أسرع من متوسط الفصل — التصنيف مش مطابق"}
    return {"ok": True, "pass": True, "verdict": "التصنيف والوقت متوافقين"}


def step_variety(steps_per_question) -> dict:
    """١١٢٧: مؤشر السؤال ذي الخطوة الواحدة — تنوّع شكلي وخطوة واحدة = بنك ضعيف."""
    ss = [int(s) for s in (steps_per_question or [])]
    if not ss:
        return {"ok": False, "verdict": "مفيش أسئلة"}
    if any(s < 1 for s in ss):
        return {"ok": False, "verdict": "عدد الخطوات لازم ١ على الأقل"}
    return _res(not all(s == 1 for s in ss), "فيه تنوّع في عدد الخطوات",
                "كل الأسئلة خطوة واحدة — البنك بيدّرب على مستوى واحد", max_steps=max(ss))


def hint_resistance(without_hint: float, with_hint: float) -> dict:
    """١١٢٨: مقياس مقاومة التلميح — تلميح بسيط بيقلب النتيجة = سؤال هش."""
    try:
        a, b = float(without_hint), float(with_hint)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "النسب لازم أرقام"}
    if not (0 <= a <= 1 and 0 <= b <= 1):
        return {"ok": False, "verdict": "النسب بين ٠ و١"}
    jump = b - a
    return _res(jump <= 0.3, "السؤال بيصمد للتلميح",
                f"التلميح رفع الأداء {round(jump * 100)}% — السؤال هش", jump=round(jump, 2))


def discrimination_sample(attempts: int, needed: int = 30) -> dict:
    """١١٣٠: مقياس التمييز داخل العينة الصغيرة — قلة المحاولات = مفيش حكم إحصائي."""
    try:
        n, k = int(attempts), int(needed)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if n < 0 or k < 1:
        return {"ok": False, "verdict": "قيم غير صالحة"}
    return _res(n >= k, f"العينة كافية ({n})",
                f"{n} محاولة أقل من {k} — التمييز مش مقيس", attempts=n)


def grammatical_agent(asks_agent: bool) -> dict:
    """١١٣٤: مولد أسئلة العامل النحوي — تسمية الوظيفة لوحدها مش كفاية."""
    return _res(asks_agent, "السؤال بيسأل عن العامل",
                "السؤال بيسأل عن الوظيفة بس — ضيف سؤال العامل")


def same_mark_different_place(items) -> dict:
    """١١٣٥: اختبار اختلاف المحل الإعرابي — علامة واحدة ومحلين مختلفين."""
    rows = [r for r in (items or []) if isinstance(r, dict)]
    marks = {}
    for r in rows:
        marks.setdefault(_w(r.get("mark")), set()).add(_w(r.get("place")))
    conflict = [m for m, places in marks.items() if m and len(places) > 1]
    if not rows:
        return {"ok": False, "verdict": "مفيش كلمات"}
    return _res(bool(conflict), "فيه كلمات بنفس العلامة ومحل مختلف",
                "مفيش تنويع في المحل الإعرابي", marks=conflict)


def isnad_variation(has_variation_questions: bool) -> dict:
    """١١٣٩: سؤال اكتشاف اختلاف السند — أسماء الرواة لوحدها مش كفاية."""
    return _res(has_variation_questions, "فيه أسئلة على اختلاف طرق الرواية",
                "البنك بيسأل عن أسماء الرواة بس — ضيف اختلاف السند")


def riwayah_vs_lafz(question_type: str) -> dict:
    """١١٤٢: قالب سؤال الرواية واللفظ — التمييز بين نص الحديث وراويه."""
    t = _w(question_type)
    if t not in ("نص", "راوي", "كلاهما"):
        return {"ok": False, "types": ["نص", "راوي", "كلاهما"], "verdict": "نوع سؤال غير معروف"}
    return _res(t in ("راوي", "كلاهما"), "السؤال بيميز الراوي عن النص",
                "البنك بيسأل على النص بس — ضيف سؤال الرواية")


def missing_given_template(givens, required) -> dict:
    """١١٤٤: قالب المسألة ذات المعطى الناقص — الطالب يتدرب يحدد الناقص."""
    g = {_w(x) for x in (givens or [])}
    r = {_w(x) for x in (required or [])}
    if not r:
        return {"ok": False, "verdict": "محتاج المعطيات المطلوبة"}
    missing = sorted(r - g)
    return _res(bool(missing), f"فيه معطى ناقص ({len(missing)}) — سؤال تدريب صالح",
                "كل المعطيات موجودة — مفيش تدريب على اكتشاف الناقص", missing=missing)


def find_error_template(steps) -> dict:
    """١١٤٦: قالب اكتشاف الخطأ العلمي — لازم خطوة خاطئة واحدة على الأقل."""
    ss = [_w(s) for s in (steps or []) if _w(s)]
    if len(ss) < 2:
        return {"ok": False, "verdict": "محتاج خطوتين على الأقل"}
    wrong = [i + 1 for i, s in enumerate(ss) if "خطأ" in s or "غلط" in s]
    if not wrong:
        return _res(False, "", "مفيش خطوة خاطئة — السؤال مش بيقيس اكتشاف الخطأ", wrong=[])
    return _res(True, f"فيه خطوة خاطئة محددة ({wrong[0]})", "", wrong=wrong)


def proof_order(steps) -> dict:
    """١١٤٧: قالب الترتيب المنطقي للبرهان — الخطوات بترتيبها الصح."""
    ss = [_w(s) for s in (steps or []) if _w(s)]
    if len(ss) < 2:
        return {"ok": False, "verdict": "محتاج خطوتين على الأقل"}
    ordered = all((ss[i].get("order") or 0) < (ss[i + 1].get("order") or 0)
                  for i in range(len(ss) - 1) if isinstance(ss[i], dict))
    if isinstance(ss[0], str):
        return {"ok": True, "pass": True, "steps": len(ss),
                "verdict": f"{len(ss)} خطوة بالترتيب المتسلسل"}
    return _res(ordered, "الخطوات بترتيبها الصحيح", "ترتيب الخطوات مش متسلسل")


def draw_from_givens(givens) -> dict:
    """١١٤٩: قالب الرسم من المعطيات — الرسم محتاج معطيين على الأقل."""
    g = [x for x in (givens or []) if x not in (None, "")]
    return _res(len(g) >= 2, f"المعطيات كفاية للرسم ({len(g)})",
                f"{len(g)} معطى مش كفاية لرسم علاقة", givens=len(g))


def boundary_case(rule: str, boundary_checked: bool) -> dict:
    """١١٥٠: سؤال استنتاج الحالة الحدية — القاعدة لوحدها مش فهم."""
    r = _w(rule)
    if not r:
        return {"ok": False, "verdict": "محتاج القاعدة"}
    return _res(boundary_checked, "فيه سؤال على الحالة الحدية",
                f"«{r}» بلا سؤال على الحدود — الفهم ناقص")


def cross_bank_duplicate(bank_a, bank_b) -> dict:
    """١١٦١: كاشف التكرار بين المواد — نفس السؤال في بنكين فرعيين."""
    a = {_w(x) for x in (bank_a or []) if _w(x)}
    b = {_w(x) for x in (bank_b or []) if _w(x)}
    if not a or not b:
        return {"ok": False, "verdict": "محتاج البنكين"}
    dup = sorted(a & b)
    return _res(not dup, "مفيش تكرار بين البنكين",
                f"{len(dup)} سؤال مكرر بين البنكين", duplicate=dup)


def example_duplicate(examples) -> dict:
    """١١٦٥: كاشف تكرار الأمثلة المصدرية — نفس المثال في أسئلة متعددة."""
    ex = [_w(e) for e in (examples or []) if _w(e)]
    if not ex:
        return {"ok": False, "verdict": "مفيش أمثلة"}
    seen, dup = set(), []
    for e in ex:
        if e in seen and e not in dup:
            dup.append(e)
        seen.add(e)
    return _res(not dup, "كل مثال مستخدم مرة",
                f"{len(dup)} مثال متكرر في أكتر من سؤال", duplicate=dup)


def essay_space(minutes: int, expected_words: int, lines: int, words_per_line: int = 8) -> dict:
    """١١٦٧: مصفوفة أطوال الإجابات المقالية — الوقت والمساحة يتناسبوا مع المطلوب."""
    try:
        m, w, l, wpl = int(minutes), int(expected_words), int(lines), int(words_per_line)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "المدخلات لازم أرقام"}
    if min(m, w, l, wpl) <= 0:
        return {"ok": False, "verdict": "القيم لازم موجبة"}
    capacity = l * wpl
    writing = w / 20  # ٢٠ كلمة في الدقيقة كتابة يدوية تقريبية
    if capacity < w:
        return {"ok": True, "pass": False, "capacity": capacity,
                "verdict": f"المساحة {capacity} كلمة والمطلوب {w} — مش هيكفي"}
    if writing > m:
        return {"ok": True, "pass": False, "capacity": capacity,
                "verdict": f"كتابة {w} كلمة تحتاج {round(writing)} دقيقة والوقت {m}"}
    return {"ok": True, "pass": True, "capacity": capacity, "verdict": "الوقت والمساحة مناسبين"}


def term_precision(terms) -> dict:
    """١١٦٩: بنك ضبط المصطلح — مصطلحات متقاربة لازم تتفصل مش تخلط."""
    ts = [_w(t) for t in (terms or []) if _w(t)]
    if len(ts) < 2:
        return {"ok": False, "verdict": "محتاج مصطلحين على الأقل"}
    close = []
    for i, a in enumerate(ts):
        for b in ts[i + 1:]:
            stem = a[:3]
            if stem and stem == b[:3] and a != b:
                close.append((a, b))
    return _res(bool(close), f"فيه {len(close)} زوج متقارب — البنك بيفرّق بينهم",
                "مفيش مصطلحات متقاربة — ضيف أزواج تفرّق", pairs=close)


def classify_statement(statement: str, categories) -> dict:
    """١١٧٠: قالب تصنيف العبارة — عبارة علمية تتصنف ضمن نوعها."""
    s = _w(statement)
    cs = [_w(c) for c in (categories or []) if _w(c)]
    if not s:
        return {"ok": False, "verdict": "محتاج العبارة"}
    return _res(len(cs) >= 2, f"التصنيف بين {len(cs)} أنواع",
                "محتاج نوعين على الأقل للتصنيف", categories=cs)


def split_paragraph(edition_a: str, edition_b: str) -> dict:
    """١١٧٧: كاشف الفقرة المنقسمة — فقرة قديمة اتقسمت في طبعة جديدة."""
    a, b = _w(edition_a), _w(edition_b)
    if not a or not b:
        return {"ok": False, "verdict": "محتاج نسختي الفقرة"}
    if a == b:
        return {"ok": True, "changed": False, "verdict": "الفقرة زي ما هي"}
    inside = a in b or b in a
    return {"ok": True, "changed": True, "split": inside,
            "verdict": ("الفقرة اتقسمت — اربط الأسئلة بالجزئين" if inside
                        else "النص اتغير — راجع الأسئلة المرتبطة")}


def cause_effect(question: str) -> dict:
    """١١٨٦: مولد سؤال السبب والنتيجة — اتجاه العلاقة لازم يكون واضح."""
    q = _w(question)
    if not q:
        return {"ok": False, "verdict": "محتاج السؤال"}
    cause = any(k in q for k in ("لماذا", "سبب", "علّة", "علل"))
    effect = any(k in q for k in ("نتيج", "يؤدي", "ينتج", "أثر"))
    if cause and effect:
        return {"ok": True, "pass": False, "direction": "مختلط",
                "verdict": "السؤال بيسأل عن السبب والنتيجة مع بعض — حدد اتجاه واحد"}
    if not cause and not effect:
        return {"ok": True, "pass": False, "direction": "غائب",
                "verdict": "السؤال مش بيحدد اتجاه العلاقة (سبب ولا نتيجة)"}
    return {"ok": True, "pass": True, "direction": "سبب" if cause else "نتيجة",
            "verdict": "اتجاه العلاقة واضح"}


def order_text(items) -> dict:
    """١١٨٧: مولد أسئلة ترتيب النص — الترتيب محتاج ٣ عناصر على الأقل."""
    it = [_w(x) for x in (items or []) if _w(x)]
    return _res(len(it) >= 3, f"{len(it)} عنصر قابلة للترتيب",
                f"{len(it)} عنصر مش كفاية لسؤال ترتيب", items=len(it))


def complete_text(sentence: str, key_term: str) -> dict:
    """١١٨٩: مولد سؤال إكمال النص — الفراغ لازم يكون على مصطلح أو شرط."""
    s, k = _w(sentence), _w(key_term)
    if not s or not k:
        return {"ok": False, "verdict": "محتاج الجملة والمصطلح"}
    return _res(k in s, f"الفراغ على «{k}»",
                "المصطلح مش في الجملة — الفراغ هيكون عشوائي")


def odd_one_out(items) -> dict:
    """١١٩٢: مولد سؤال العبارة الدخيلة — عناصر متجانسة وواحدة دخيلة."""
    it = [_w(x) for x in (items or []) if _w(x)]
    if len(it) < 3:
        return {"ok": False, "verdict": "محتاج ٣ عناصر على الأقل"}
    groups = {}
    for x in it:
        groups.setdefault(x[:3], []).append(x)
    biggest = max(groups.values(), key=len)
    return _res(len(it) - len(biggest) == 1,
                f"الدخيلة واضحة: {[x for x in it if x not in biggest][0]}",
                "مش عنصر واحد دخيل — إما مفيش تجانس أو فيه أكتر من دخيل")
