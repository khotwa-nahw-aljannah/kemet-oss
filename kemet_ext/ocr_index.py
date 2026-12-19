"""فهرسة الصور والملاحظات (chatgpt 12، ٣٣ بندًا): ظلال، حبر، إطارات، علامات، تشكيل عربي،
رموز، كلمات غير محسومة، فهرسة الصفحات، بحث بالمرادف/الهامش/الجدول/الرسم، وربط الملاحظات
بالمصادر والصفحات.

القاعدة: اللي مش محسوم يتسجّل مش يتخمّن.
"""
from __future__ import annotations

import re

_MARKS = {"*": "مراجعة", "!": "مهم", "?": "مش فاهمه"}
_LETTER_FORMS = {
    "ب": {"أول": "بـ", "وسط": "ـبـ", "آخر": "ـب"},
    "ع": {"أول": "عـ", "وسط": "ـعـ", "آخر": "ـع"},
}


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def shadow_removal(regions) -> dict:
    """١٥٠٤: ظلال اليد أو الهاتف — مناطق مظللة بتحجب الكتابة."""
    rows = [r for r in (regions or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش مناطق مظللة مسجلة"}
    bad = [r for r in rows if float(r.get("area_pct") or 0) > 20
           and float(r.get("contrast") or 1) < 0.4]
    return {"ok": not bad, "bad": len(bad),
            "verdict": (f"{len(bad)} منطقة ظلها بيغطي الكتابة — صوّر تاني بإضاءة جانب واحد"
                        if bad else "الظلال مش مؤثرة على القراءة")}


def ink_paper_separation(ink_contrast: float, min_contrast: float = 0.5) -> dict:
    """١٥٠٥: فصل لون الحبر عن الورق."""
    try:
        c, m = float(ink_contrast), float(min_contrast)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "التباين لازم رقم"}
    if not 0 <= c <= 1:
        return {"ok": False, "verdict": "التباين بين ٠ و١"}
    return {"ok": c >= m, "contrast": c,
            "verdict": (f"التباين كافي ({c})" if c >= m
                        else f"التباين {c} ضعيف — الورق الملون بيخلط الحبر")}


def boxed_definition(text: str, boxed: bool) -> dict:
    """١٥١٤: تمييز المربع حول التعريف."""
    t = _w(text)
    if not boxed:
        return {"ok": True, "found": bool(t), "boxed": False,
                "verdict": ("تعريف عادي مستخرج" if t else "مفيش نص")}
    if not t:
        return {"ok": False, "boxed": True,
                "verdict": "التعريف جوه إطار وفشل استخراجه — حدّد الإطار وأعد الاستخراج"}
    return {"ok": True, "found": True, "boxed": True, "definition": t,
            "verdict": "التعريف اتقرأ من الإطار"}


def side_marks(marks) -> dict:
    """١٥١٦: النجوم وعلامات الجانب اللي بيحطها الطالب."""
    ms = [_w(m) for m in (marks or []) if _w(m)]
    if not ms:
        return {"ok": True, "found": {}, "verdict": "مفيش علامات جانبية"}
    found = {}
    for m in ms:
        found[m] = _MARKS.get(m, "علامة خاصة بالطالب")
    return {"ok": True, "found": found,
            "verdict": f"{len(found)} علامة بمعناها"}


def interlinear_addition(line: str, addition: str, attached: bool) -> dict:
    """١٥١٩: كلمة مضافة فوق السطر — ما تتقراش كجزء من السطر."""
    l, a = _w(line), _w(addition)
    if not l or not a:
        return {"ok": False, "verdict": "محتاج السطر والإضافة"}
    if attached:
        return {"ok": True, "separate": False,
                "verdict": f"الإضافة «{a}» اندمجت في السطر — لازم تفصلها"}
    return {"ok": True, "separate": True, "line": l, "addition": a,
            "verdict": f"«{a}» اتقرأت إضافة مستقلة عن السطر"}


def alef_maqsura(word: str) -> dict:
    """١٥٢٥: الألف المقصورة مقابل الياء اليدوية."""
    w = _w(word)
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    if w.endswith("ى"):
        return {"ok": True, "form": "ألف مقصورة", "normalized": w[:-1] + "ا",
                "verdict": f"«{w}» بتنتهي بألف مقصورة — تتكتب ى وتتقرأ ألف"}
    if w.endswith("ي"):
        return {"ok": True, "form": "ياء", "normalized": w,
                "verdict": f"«{w}» بتنتهي بياء"}
    return {"ok": True, "form": None, "verdict": "الكلمة مش بتنتهي بألف ولا ياء"}


def ta_marbuta(word: str, read_as: str = "") -> dict:
    """١٥٢٦: التاء المربوطة والهاء."""
    w = _w(word)
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    if not w.endswith("ة"):
        return {"ok": True, "applies": False, "verdict": "الكلمة مش بتاء مربوطة"}
    r = _w(read_as)
    if r.endswith("ه") and not r.endswith("ة"):
        return {"ok": False, "applies": True,
                "verdict": f"«{w}» بتاء مربوطة واتقرأت «{r}» بهاء — بتغيّر المعنى"}
    return {"ok": True, "applies": True, "verdict": f"«{w}» بتاء مربوطة صح"}


def letter_forms(letter: str, position: str) -> dict:
    """١٥٢٩: أشكال الحرف حسب موضعه."""
    l, p = _w(letter), _w(position)
    if not l:
        return {"ok": False, "verdict": "محتاج الحرف"}
    if p not in ("أول", "وسط", "آخر", "منفصل"):
        return {"ok": False, "positions": ["أول", "وسط", "آخر", "منفصل"],
                "verdict": "موضع غير معروف"}
    forms = _LETTER_FORMS.get(l)
    if forms and p in forms:
        return {"ok": True, "letter": l, "position": p, "form": forms[p],
                "verdict": f"«{l}» في {p} الكلمة: {forms[p]}"}
    return {"ok": True, "letter": l, "position": p, "form": l,
            "verdict": f"«{l}» في {p} الكلمة بيتغير شكله — راجع الجدول"}


def arrow_symbol(found: bool, symbol: str = "→") -> dict:
    """١٥٣٦: السهم في المعادلات — بيختفي في الاستخراج."""
    s = _w(symbol) or "→"
    if found:
        return {"ok": True, "found": True, "verdict": f"السهم {s} اتقرأ"}
    return {"ok": False, "found": False,
            "verdict": f"السهم {s} ضاع في الاستخراج — اتجاه التفاعل مش واضح"}


def unresolved_words(words) -> dict:
    """١٥٤٨: سجل الكلمة غير المحسومة — تتسجل مرة وتتسأل."""
    ws = [_w(w) for w in (words or []) if _w(w)]
    if not ws:
        return {"ok": True, "unresolved": [], "verdict": "مفيش كلمات غامضة"}
    return {"ok": True, "unresolved": ws,
            "ask": f"الكلمات دي مش واضحة: {'، '.join(ws)} — اكتبها صح",
            "verdict": f"{len(ws)} كلمة محتاجة تأكيد من الطالب"}


def duplicate_from_shadow(occurrences) -> dict:
    """١٥٥٠: نص مكرر بسبب الظلال أو النسخ البصري."""
    rows = [r for r in (occurrences or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش مواضع مسجلة"}
    dup = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if _w(a.get("word")) == _w(b.get("word")) and _w(a.get("word")):
                try:
                    close = abs(float(a.get("pos") or 0) - float(b.get("pos") or 0)) < 5
                except (TypeError, ValueError):
                    close = False
                if close and _w(a.get("word")) not in dup:
                    dup.append(_w(a["word"]))
    return {"ok": not dup, "duplicate": dup,
            "verdict": (f"«{dup[0]}» اتقرأت مرتين بسبب الظل" if dup
                        else "مفيش تكرار بصري")}


def index_pages_not_pdf(pages) -> dict:
    """١٥٥٧: فهرسة الصور صفحة صفحة بدل دمجها في PDF واحد."""
    ps = [p for p in (pages or []) if p not in (None, "")]
    if not ps:
        return {"ok": False, "verdict": "مفيش صفحات"}
    return {"ok": True, "indexed": [{"page": i + 1, "id": str(p)} for i, p in enumerate(ps)],
            "verdict": f"{len(ps)} صفحة مفهرسة كل واحدة لوحدها — مش مستند واحد"}


def page_vs_question_number(printed: str, question_no: str) -> dict:
    """١٥٦٠: رقم الصفحة مقابل رقم السؤال."""
    p, q = _w(printed), _w(question_no)
    if not p or not q:
        return {"ok": False, "verdict": "محتاج الرقمين"}
    return {"ok": True, "ambiguous": p == q, "page": p, "question": q,
            "verdict": ("الرقمين متطابقين — لازم توضيح: صفحة ولا سؤال؟" if p == q
                        else "الرقمين متمايزين")}


def lesson_start(layout: dict) -> dict:
    """١٥٦٢: بداية الدرس من تصميم الصفحة."""
    if not isinstance(layout, dict) or not layout:
        return {"ok": False, "verdict": "محتاج تصميم الصفحة"}
    title = _w(layout.get("title"))
    if title:
        return {"ok": True, "start": title, "verdict": f"الدرس بيبدأ من «{title}»"}
    first = _w(layout.get("first_line"))
    if first:
        return {"ok": True, "start": first, "weak": True,
                "verdict": "مفيش عنوان — بداية الدرس مستنتجة من أول سطر (محتاجة تأكيد)"}
    return {"ok": False, "verdict": "مش قادر أحدد بداية الدرس"}


def synonym_search(query: str, page_text: str) -> dict:
    """١٥٧٢: البحث بالمرادفات — الطالب بيكتب بكلامه."""
    q, t = _w(query), _w(page_text)
    if not q or not t:
        return {"ok": False, "verdict": "محتاج الاستعلام والنص"}
    stem = q[:3]
    hit = stem in t
    return {"ok": True, "found": hit, "stem": stem,
            "verdict": (f"لقيت «{q}» بجذرها في الصفحة" if hit
                        else f"«{q}» مش موجودة بالجذر «{stem}» — جرّب كلمة تانية")}


def margin_search(query: str, region: str, matches) -> dict:
    """١٥٧٤: البحث داخل هامش الصفحة."""
    q = _w(query)
    r = _w(region)
    if not q:
        return {"ok": False, "verdict": "محتاج الاستعلام"}
    if r not in ("هامش", "متن"):
        return {"ok": False, "regions": ["هامش", "متن"], "verdict": "منطقة غير معروفة"}
    ms = [_w(m) for m in (matches or []) if _w(m)]
    return {"ok": True, "region": r, "matches": ms,
            "verdict": f"{len(ms)} نتيجة في {r} للاستعلام «{q}»"}


def table_search(query: str, tables) -> dict:
    """١٥٧٩: البحث عن جدول داخل الكتاب المصور."""
    q = _w(query)
    rows = [r for r in (tables or []) if isinstance(r, dict)]
    if not q or not rows:
        return {"ok": False, "verdict": "محتاج الاستعلام والجداول"}
    hit = [r for r in rows if q in _w(r.get("caption")) or q[:3] in _w(r.get("caption"))]
    return {"ok": True, "found": hit,
            "verdict": (f"لقيت {len(hit)} جدول بالعنوان" if hit
                        else "مفيش جدول بالعنوان ده — ابحث بمحتوى الجدول")}


def definition_search(query: str, items) -> dict:
    """١٥٨٢: البحث عن التعريفات — تفريقها عن الأمثلة."""
    q = _w(query)
    rows = [r for r in (items or []) if isinstance(r, dict)]
    if not q or not rows:
        return {"ok": False, "verdict": "محتاج الاستعلام والعناصر"}
    defs = [r for r in rows if _w(r.get("kind")) == "تعريف" and q[:3] in _w(r.get("text"))]
    return {"ok": True, "definitions": defs,
            "verdict": (f"{len(defs)} تعريف مطابق" if defs else "مفيش تعريف مطابق — اللي موجود أمثلة")}


def reason_search(query: str, items) -> dict:
    """١٥٨٣: البحث عن التعليلات المكتوبة."""
    q = _w(query)
    rows = [r for r in (items or []) if isinstance(r, dict)]
    if not q:
        return {"ok": False, "verdict": "محتاج الاستعلام"}
    marks = ("لأن", "لذلك", "سبب", "تعليل", "لِـ")
    hit = [r for r in rows if q[:3] in _w(r.get("text"))
           and any(m in _w(r.get("text")) for m in marks)]
    return {"ok": True, "reasons": hit,
            "verdict": (f"{len(hit)} تعليل مطابق" if hit else "مفيش تعليل مكتوب مطابق")}


def comparison_search(query: str, items) -> dict:
    """١٥٨٤: البحث عن المقارنات المكتوبة."""
    q = _w(query)
    rows = [r for r in (items or []) if isinstance(r, dict)]
    if not q:
        return {"ok": False, "verdict": "محتاج الاستعلام"}
    marks = ("بين", "مقابل", "الفرق", "أما")
    hit = [r for r in rows if q[:3] in _w(r.get("text"))
           and any(m in _w(r.get("text")) for m in marks)]
    return {"ok": True, "comparisons": hit,
            "verdict": (f"{len(hit)} مقارنة مطابقة" if hit else "مفيش مقارنة مكتوبة مطابقة")}


def sketch_match(sketch_features, stored_features, threshold: float = 0.6) -> dict:
    """١٥٨٧: البحث بمخطط مرسوم يدويًا."""
    a = {_w(x) for x in (sketch_features or []) if _w(x)}
    b = {_w(x) for x in (stored_features or []) if _w(x)}
    if not a or not b:
        return {"ok": False, "verdict": "محتاج ملامح الرسم والمرشحين"}
    try:
        th = float(threshold)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "العتبة لازم رقم"}
    score = len(a & b) / len(a | b)
    return {"ok": True, "match": score >= th, "score": round(score, 2),
            "verdict": (f"المخطط مطابق ({round(score * 100)}%)" if score >= th
                        else f"أقرب تشابه {round(score * 100)}% — مش كفاية")}


def link_teacher_correction(attempt_id: str, correction: str) -> dict:
    """١٥٩٩: ربط تصحيح المدرس بالمحاولة الأصلية."""
    a, c = _w(attempt_id), _w(correction)
    if not a or not c:
        return {"ok": False, "verdict": "محتاج رقم المحاولة والتصحيح"}
    return {"ok": True, "attempt": a, "correction": c,
            "verdict": f"التصحيح مربوط بالمحاولة {a} — مش سجل منفصل"}


def note_multi_lesson(note: str, lessons) -> dict:
    """١٦٠٢: الملاحظة الواحدة تخص أكتر من درس."""
    n = _w(note)
    ls = [_w(x) for x in (lessons or []) if _w(x)]
    if not n:
        return {"ok": False, "verdict": "محتاج الملاحظة"}
    if not ls:
        return {"ok": False, "verdict": "محتاج الدروس المرشحة"}
    return {"ok": True, "note": n, "lessons": ls,
            "verdict": f"الملاحظة مربوطة بـ{len(ls)} درس: {'، '.join(ls)}"}


def note_answers_question(note: str, question: str, markers=()) -> dict:
    """١٦٠٣: الملاحظة اللي تخص سؤالًا بعينه بلا ربط صريح."""
    n, q = _w(note), _w(question)
    if not n or not q:
        return {"ok": False, "verdict": "محتاج الملاحظة والسؤال"}
    ms = [_w(m) for m in (markers or []) if _w(m)]
    words = re.findall(r"[\u0621-\u064a]{3,}", q)
    shared = [m for m in ms if m in n and m in q] or [x for x in words if x in n]
    return {"ok": bool(shared), "linked": bool(shared), "shared": shared,
            "verdict": (f"الملاحظة بتجاوب على السؤال (اشتراك: {'، '.join(shared)})" if shared
                        else "مفيش دليل إن الملاحظة تخص السؤال ده")}


def note_two_sources(note: str, sources) -> dict:
    """١٦٠٤: ملاحظة بتجمع بين مصدرين متوافقين."""
    n = _w(note)
    ss = [_w(s) for s in (sources or []) if _w(s)]
    if not n:
        return {"ok": False, "verdict": "محتاج الملاحظة"}
    if len(ss) < 2:
        return {"ok": False, "verdict": "محتاج مصدرين على الأقل"}
    return {"ok": True, "sources": ss,
            "verdict": f"الملاحظة مربوطة بمصدرين: {' + '.join(ss)}"}


def wrong_page_link(note_page: str, actual_page: str) -> dict:
    """١٦٠٧: كشف الإحالة لصفحة خاطئة."""
    n, a = _w(note_page), _w(actual_page)
    if not n or not a:
        return {"ok": False, "verdict": "محتاج الصفحتين"}
    return {"ok": n == a, "note_page": n, "actual": a,
            "verdict": ("الإحالة صح" if n == a
                        else f"الملاحظة بتشاور على صفحة {n} والمحتوى في {a} — تتصلح")}


def source_shift(note: str, old_source: str, new_source: str) -> dict:
    """١٦١١: ملاحظة غيّرت مصدرها أثناء التنظيم."""
    n = _w(note)
    o, x = _w(old_source), _w(new_source)
    if not n or not o or not x:
        return {"ok": False, "verdict": "محتاج الملاحظة والمصدرين"}
    return {"ok": True, "shifted": o != x, "history": [o, x],
            "verdict": (f"الملاحظة انتقلت من {o} لـ{x}" if o != x else "المصدر ما اتغيرش")}


def page_voice_note(page: str, audio_id: str) -> dict:
    """١٦١٥: ملاحظة صوتية مرتبطة بصفحة."""
    p, a = _w(page), _w(audio_id)
    if not p or not a:
        return {"ok": False, "verdict": "محتاج الصفحة والتسجيل"}
    return {"ok": True, "page": p, "audio": a,
            "verdict": f"تسجيل {a} مربوط بصفحة {p}"}


def board_photo_to_page(photo: str, page: str) -> dict:
    """١٦١٦: ربط صورة السبورة بصفحة الكراسة."""
    ph, pg = _w(photo), _w(page)
    if not ph or not pg:
        return {"ok": False, "verdict": "محتاج الصورة والصفحة"}
    return {"ok": True, "photo": ph, "page": pg,
            "verdict": f"صورة السبورة {ph} مربوطة بصفحة {pg}"}


def footnote_number(footnote: str, marker: str) -> dict:
    """١٦٢٧: ربط الحاشية برقمها."""
    f, m = _w(footnote), _w(marker)
    if not f or not m:
        return {"ok": False, "verdict": "محتاج الحاشية وعلامتها"}
    return {"ok": m in f, "footnote": f, "marker": m,
            "verdict": (f"الحاشية {m} مربوطة بعلامتها" if m in f
                        else f"علامة {m} مش في الحاشية — الربط ناقص")}


def header_vs_body(header: str, body: str) -> dict:
    """١٦٢٩: فصل رأس الصفحة عن المتن."""
    h, b = _w(header), _w(body)
    if not h or not b:
        return {"ok": False, "verdict": "محتاج الرأس والمتن"}
    leaked = [w for w in h.split() if len(w) > 2 and w in b]
    return {"ok": not leaked, "leaked": leaked,
            "verdict": ("رأس الصفحة دخل في المتن: " + "، ".join(leaked) if leaked
                        else "الرأس منفصل عن المتن")}


def sidebar_order(sidebar: str, paragraph: str, position: str) -> dict:
    """١٦٣١: ترتيب قراءة الصناديق الجانبية."""
    s, p = _w(sidebar), _w(paragraph)
    pos = _w(position)
    if not s or not p:
        return {"ok": False, "verdict": "محتاج الصندوق والفقرة"}
    if pos not in ("قبل", "بعد"):
        return {"ok": False, "positions": ["قبل", "بعد"], "verdict": "موضع غير معروف"}
    return {"ok": pos == "بعد", "position": pos,
            "verdict": ("الصندوق بيتقرأ بعد الفقرة" if pos == "بعد"
                        else "الصندوق اندمج في نص الفقرة — لازم يترتب بعده")}


def drawing_only_page(text_length: int, has_drawing: bool) -> dict:
    """١٦٣٣: صفحة برسم بس — لازم تتفهرس بالرسم مش بالنص."""
    try:
        n = int(text_length)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "طول النص لازم رقم"}
    if n < 0:
        return {"ok": False, "verdict": "طول النص مش بالسالب"}
    if n < 20 and has_drawing:
        return {"ok": True, "indexed": True, "by": "رسم",
                "verdict": "الصفحة فيها رسم بس — اتفهرست بالرسم"}
    if n < 20 and not has_drawing:
        return {"ok": False, "verdict": "صفحة شبه فاضية بلا نص ولا رسم"}
    return {"ok": True, "indexed": True, "by": "نص", "verdict": "اتفهرست بالنص"}
