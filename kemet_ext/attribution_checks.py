"""دقة النسبة والتوثيق (chatgpt 13، ٢٢ بندًا): شاهد ومتابعة، صيغ الأداء، أحكام المحققين
والطبعات، الصحيح لذاته ولغيره، عدّ الآي، السجود والوقف، الحكم والتعليل، الكراهة،
رجوع العالم عن قوله، هوية صاحب القول، وفاحصات النسبة والحذف في الاقتباس.

القاعدة: النسبة ما تتقالش إلا بدليل، واللي مش متأكد منه يتسجّل كـ«غير مؤكد».
"""
from __future__ import annotations

import re

_FORMS = {
    "حدثنا": "أداء صريح من الشيخ",
    "أنبأنا": "أداء صريح بالإخبار",
    "عن": "عنعنة — تحتاج ثبوت اللقاء",
    "سمعت": "سماع صريح",
}
_WAQF = {"م": "وقف لازم", "ج": "وقف جائز", "قلى": "الوقف أولى", "صلے": "الوصل أولى"}


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def shahid_vs_mutaba(term: str) -> dict:
    """١٦٥٢: الشاهد مقابل المتابعة."""
    t = _w(term)
    if t not in ("شاهد", "متابعة"):
        return {"ok": False, "kinds": ["شاهد", "متابعة"], "verdict": "نوع غير معروف"}
    meaning = ("حديث من صحابي آخر يوافق اللفظ" if t == "شاهد"
               else "راوی آخر يوافق الراوي في الرواية")
    return {"ok": True, "kind": t, "meaning": meaning, "verdict": f"{t}: {meaning}"}


def multi_book_riwayah(same_text_books) -> dict:
    """١٦٦٥: الرواية في عدة مصنفات — مش أحاديث مختلفة."""
    bs = [_w(b) for b in (same_text_books or []) if _w(b)]
    if not bs:
        return {"ok": False, "verdict": "محتاج أسماء المصنفات"}
    if len(bs) == 1:
        return {"ok": True, "distinct": 1, "verdict": f"الرواية في {bs[0]} بس"}
    return {"ok": True, "distinct": 1, "books": bs,
            "verdict": f"نفس الرواية في {len(bs)} مصنفات — تتحسب رواية واحدة مش {len(bs)} أحاديث"}


def performance_formula(formula: str) -> dict:
    """١٦٧٢: صيغة الأداء — عن وأنبأنا وسمعت مش متطابقة."""
    f = _w(formula)
    if not f:
        return {"ok": False, "verdict": "محتاج صيغة الأداء"}
    for k, v in _FORMS.items():
        if f.startswith(k):
            return {"ok": True, "formula": k, "meaning": v, "verdict": f"«{k}»: {v}"}
    return {"ok": False, "forms": list(_FORMS), "verdict": "صيغة أداء غير معروفة"}


def checker_ruling(checker: str, ruling: str, book_author: str = "") -> dict:
    """١٦٧٧: حكم المحقق — يتنسب لصاحبه صراحةً."""
    c, r = _w(checker), _w(ruling)
    if not c or not r:
        return {"ok": False, "verdict": "محتاج اسم المحقق والحكم"}
    a = _w(book_author)
    note = f" (تعليق المحقق {c}" + (f"، لا كلام {a}" if a else "") + ")"
    return {"ok": True, "checker": c, "ruling": r, "attribution": note,
            "verdict": f"الحكم «{r}» منسوب لـ{c}{note} — مش للمؤلف"}


def edition_ruling(editions: dict) -> dict:
    """١٦٧٨: اختلاف الحكم بين الطبعات."""
    if not isinstance(editions, dict) or not editions:
        return {"ok": False, "verdict": "محتاج الطبعات وأحكامها"}
    vals = {_w(v) for v in editions.values()}
    if len(vals) == 1:
        return {"ok": True, "uniform": True, "ruling": vals.pop(),
                "verdict": "الحكم واحد في كل الطبعات"}
    return {"ok": True, "uniform": False, "per_edition": {k: _w(v) for k, v in editions.items()},
            "verdict": "الحكم مختلف بين الطبعات — يتقال لكل طبعة حكمها"}


def sahih_li_ghairih(label: str, has_support: bool) -> dict:
    """١٦٨١: الصحيح لذاته مقابل الصحيح لغيره."""
    l = _w(label)
    if l not in ("صحيح لذاته", "صحيح لغيره"):
        return {"ok": False, "kinds": ["صحيح لذاته", "صحيح لغيره"], "verdict": "تصنيف غير معروف"}
    if l == "صحيح لغيره" and not has_support:
        return {"ok": False, "verdict": "«صحيح لغيره» محتاج شواهد — مفيش دليل مسجّل"}
    reason = ("إسناده متصل ورجاله ثقات" if l == "صحيح لذاته"
              else "فيه ضعف انجبر بمتابعات وشواهد")
    return {"ok": True, "label": l, "reason": reason, "verdict": f"{l}: {reason}"}


def ayah_count_system(system: str, number: int, reference: int) -> dict:
    """١٦٩٠: اختلاف أنظمة عدّ الآي — مش اختلاف نص."""
    s = _w(system)
    if not s:
        return {"ok": False, "verdict": "محتاج نظام العد"}
    try:
        n, r = int(number), int(reference)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الأرقام مطلوبة"}
    if n == r:
        return {"ok": True, "same": True, "system": s, "verdict": "الرقم متطابق"}
    return {"ok": True, "same": False, "system": s, "delta": n - r,
            "verdict": (f"فرق {n - r} في العد بنظام {s} — اختلاف عدّ مش اختلاف نص")}


def sajdah_position(verse: str, expected: str) -> dict:
    """١٧٠٢: مواضع سجود التلاوة."""
    v, e = _w(verse), _w(expected)
    if not v or not e:
        return {"ok": False, "verdict": "محتاج الموضع والمتوقع"}
    return {"ok": v == e, "verse": v, "expected": e,
            "verdict": (f"سجدة في {v} صح" if v == e
                        else f"السجدة في {e} مش {v} — راجع المصحف")}


def waqf_type(sign: str) -> dict:
    """١٧٠٣: الوقف اللازم والجائز — العلامة مش حكم مطلق على كل الطرق."""
    s = _w(sign)
    if not s:
        return {"ok": False, "verdict": "محتاج علامة الوقف"}
    if s not in _WAQF:
        return {"ok": False, "signs": list(_WAQF), "verdict": "علامة وقف غير معروفة"}
    return {"ok": True, "sign": s, "rule": _WAQF[s],
            "note": "الحكم على طريقة الأداء المشهورة، مش على كل قراءة",
            "verdict": f"«{s}»: {_WAQF[s]}"}


def ruling_vs_reason(ruling: str, reason: str) -> dict:
    """١٧٣٦: فصل الحكم الفقهي عن تعليل صاحبه."""
    r, why = _w(ruling), _w(reason)
    if not r:
        return {"ok": False, "verdict": "محتاج الحكم"}
    if not why:
        return {"ok": True, "has_reason": False, "ruling": r,
                "verdict": f"الحكم «{r}» بلا تعليل مذكور — ما نخترعش تعليل"}
    return {"ok": True, "has_reason": True, "ruling": r, "reason": why,
            "verdict": f"الحكم «{r}» منفصل عن تعليله «{why}»"}


def makruh_usage(context: str) -> dict:
    """١٧٣٨: ألفاظ الكراهة — ليها أكتر من معنى حسب المذهب والاستعمال."""
    c = _w(context)
    if not c:
        return {"ok": False, "verdict": "محتاج سياق الاستعمال"}
    meanings = {"تحريمي": "مكروه كراهة تحريمية = حرام عند غير الحنفية",
                "تنزيهي": "مكروه كراهة تنزيهية = خلاف الأولى",
                "خلاف الأولى": "تركه أفضل وليس مأثومًا"}
    for k, v in meanings.items():
        if k in c:
            return {"ok": True, "sense": k, "meaning": v, "verdict": f"مكروه هنا: {v}"}
    return {"ok": False, "senses": list(meanings),
            "verdict": "«مكروه» بلا بيان المعنى — لازم توضيح أي كراهة"}


def retracted_view(old_view: str, retraction: str = "") -> dict:
    """١٧٤٤: رجوع العالم عن قوله — القديم ما يتعرضش كأنه معتمد."""
    o = _w(old_view)
    if not o:
        return {"ok": False, "verdict": "محتاج القول القديم"}
    r = _w(retraction)
    if not r:
        return {"ok": True, "retracted": False, "view": o,
                "verdict": f"«{o}» مفيش نص برجوع صاحبه عنه"}
    return {"ok": True, "retracted": True, "view": o, "retraction": r,
            "verdict": f"«{o}» اتقال ثم رجع عنه صاحبه — المعتمد الرجوع: {r}"}


def scholar_identity(name: str, candidates) -> dict:
    """١٧٥٢: هوية صاحب القول عند تشابه الأسماء."""
    n = _w(name)
    cs = [_w(c) for c in (candidates or []) if _w(c)]
    if not n:
        return {"ok": False, "verdict": "محتاج الاسم"}
    if not cs:
        return {"ok": False, "verdict": "محتاج المرشحين المحتملين"}
    if len(cs) == 1:
        return {"ok": True, "resolved": cs[0], "verdict": f"المقصود {cs[0]}"}
    return {"ok": False, "ambiguous": cs,
            "verdict": f"الاسم «{n}» ينطبق على {len(cs)}: {'، '.join(cs)} — لازم تحديد"}


def author_death_year(name: str, year: int, known: int) -> dict:
    """١٧٥٤: تاريخ وفاة المؤلف عند العزو."""
    n = _w(name)
    if not n:
        return {"ok": False, "verdict": "محتاج اسم المؤلف"}
    try:
        y, k = int(year), int(known)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "السنوات لازم أرقام"}
    if y == k:
        return {"ok": True, "match": True, "verdict": f"{n} (ت {k}هـ) مطابق"}
    return {"ok": False, "match": False,
            "verdict": f"{n} اتقال (ت {y}هـ) والمعروف (ت {k}هـ) — يمكن خلط مع مؤلف آخر"}


def miracle_story(source: str, source_kind: str = "") -> dict:
    """١٧٦٤: نسبة المعجزات والكرامات — لازم مصدرها يتقال."""
    s = _w(source)
    k = _w(source_kind)
    if not s:
        return {"ok": False, "verdict": "القصة بلا مصدر — ما تتنقلش كنسبة مؤكدة"}
    if k not in ("صحيح", "ضعيف", "مجهول", "منقطع"):
        return {"ok": False, "kinds": ["صحيح", "ضعيف", "مجهول", "منقطع"],
                "verdict": "محتاج حالة الإسناد للقصة"}
    return {"ok": k == "صحيح", "source": s, "kind": k,
            "verdict": (f"القصة بمصدر {k}" if k == "صحيح"
                        else f"القصة إسنادها {k} — تتنقل للعبرة مع بيان ضعفها")}


def sufi_attribution(quote: str, source_kind: str = "") -> dict:
    """١٧٦٥: الأقوال المنسوبة للصوفية — النقل المتكرر مش دليل."""
    q = _w(quote)
    k = _w(source_kind)
    if not q:
        return {"ok": False, "verdict": "محتاج العبارة"}
    if k in ("مصدر أصلي", "مؤلف معروف"):
        return {"ok": True, "verified": True, "verdict": f"«{q}» بمصدر {k}"}
    return {"ok": True, "verified": False,
            "verdict": f"«{q}» متكررة بلا مصدر أصلي — تتنقل كـ«منسوبة» مش كقول مثبت"}


def ellipsis_in_quote(removed: str, meaning_changed: bool) -> dict:
    """١٧٦٧: علامات الحذف في الاقتباس."""
    r = _w(removed)
    if not r:
        return {"ok": True, "allowed": True, "verdict": "مفيش حذف في الاقتباس"}
    if meaning_changed:
        return {"ok": False, "allowed": False,
                "verdict": "الحذف غيّر المعنى — ممنوع، اذكر النص كامل أو ما تقتبسش"}
    return {"ok": True, "allowed": True, "removed": r,
            "verdict": "الحذف مش مؤثر — يتعلّم بـ(…)"}


def poem_attribution(poet: str, verified: bool, source: str = "") -> dict:
    """١٧٦٩: نسبة الشعر الديني."""
    p = _w(poet)
    if not p:
        return {"ok": False, "verdict": "محتاج اسم الشاعر"}
    s = _w(source)
    if verified:
        return {"ok": True, "verified": True, "poet": p, "source": s,
                "verdict": f"البيت لـ{p}" + (f" ({s})" if s else "")}
    return {"ok": True, "verified": False, "poet": p,
            "verdict": f"نسبة البيت لـ{p} غير مؤكدة — تتكتب «يُنسب إلى»"}


def footnote_attribution(note_text: str, book_author: str, note_owner: str = "") -> dict:
    """١٧٧٤: الحواشي المنقولة — تعليق الحاشية مش دايماً لصاحب الكتاب."""
    n, a = _w(note_text), _w(book_author)
    o = _w(note_owner)
    if not n or not a:
        return {"ok": False, "verdict": "محتاج نص الحاشية وصاحب الكتاب"}
    if o and o != a:
        return {"ok": True, "attributed_to": o,
                "verdict": f"الحاشية لـ{o} مش لـ{a} — تتقال بنسبتها"}
    if not o:
        return {"ok": False,
                "verdict": "مش معروف صاحب الحاشية — ما تنسبهاش لصاحب الكتاب تلقائيًا"}
    return {"ok": True, "attributed_to": a, "verdict": f"الحاشية لـ{a}"}


def double_attribution(scholars) -> dict:
    """١٧٧٥: النسبة المزدوجة — قول واحد لعالمين في موضعين."""
    ss = [_w(s) for s in (scholars or []) if _w(s)]
    if not ss:
        return {"ok": False, "verdict": "محتاج أسماء المنسوب إليهم"}
    if len(ss) == 1:
        return {"ok": True, "scholars": ss, "verdict": f"القول منسوب لـ{ss[0]}"}
    return {"ok": False, "scholars": ss,
            "verdict": f"القول منسوب لـ{len(ss)} ({'، '.join(ss)}) — لازم تحديد واحد بدليله"}


def title_match(title: str, page_title: str) -> dict:
    """١٧٨٥: تطابق عنوان المصدر مع الصفحة."""
    t, p = _w(title), _w(page_title)
    if not t or not p:
        return {"ok": False, "verdict": "محتاج العنوانين"}
    if t == p:
        return {"ok": True, "match": True, "verdict": "العنوان مطابق للصفحة"}
    if t[:6] and t[:6] in p:
        return {"ok": True, "match": "جزئي",
                "verdict": "العنوان قريب بس مش مطابق — راجع محتوى الصفحة قبل النسبة"}
    return {"ok": False, "match": False,
            "verdict": "العنوان مش مطابق للصفحة — النتيجة دي مش المصدر"}


def witness_independence(pages) -> dict:
    """١٧٨٧: استقلال الشاهد — صفحات كلها من مرجع واحد مش شواهد مستقلة."""
    rows = [r for r in (pages or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش صفحات"}
    sources = {_w(r.get("source")) for r in rows if _w(r.get("source"))}
    if not sources:
        return {"ok": False, "verdict": "كل صفحة بلا مصدر — الاستقلال مش معروف"}
    independent = len(sources) > 1
    return {"ok": True, "pass": independent, "sources": sorted(sources),
            "verdict": (f"{len(sources)} مصادر مستقلة" if independent
                        else "كل الصفحات من مرجع واحد — شاهد واحد مش شواهد")}
