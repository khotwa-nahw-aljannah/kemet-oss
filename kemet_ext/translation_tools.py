"""أدوات الترجمة واللغات (chatgpt batch 05 medium): مترجم المستندات الرسمية، مقارن اللهجات،
محرر الرسائل الرسمية الأجنبية، مترجم المصطلح الثقافي، التلخيص ثنائي اللغة، قاموس الجذور، مراجع
النطق المقارن، البريد الدولي، الاختصارات الأجنبية، الترجمة الإبداعية، الحوار اليومي، مقارنة أساليب
الكتابة، المصطلحات الجامعية، الترجمة الحساسة، والتبديل اللغوي.

بنود: ٥١٦–٥٣٠ (chatgpt 05). القاعدة: الدالة بتفحص وترتب وتطلب الناقص — مش بتخترع ترجمة.
"""
from __future__ import annotations

import re

ABBR = {"PDF": "صيغة مستند محمول", "USB": "ناقل بيانات عام", "SMS": "رسالة نصية قصيرة",
        "API": "واجهة برمجة", "GPS": "نظام تحديد المواقع", "URL": "عنوان صفحة",
        "OCR": "قراءة نص من صورة"}


def _w(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _list(values) -> list:
    out = []
    for v in values or []:
        s = _w(v)
        if s and s not in out:
            out.append(s)
    return out


def official_document(doc_type: str, sections, language: str = "") -> dict:
    """٥١٦: مترجم المستندات الرسمية — الشكل الرسمي يتحفظ زي ما هو."""
    d = _w(doc_type)
    ss = _list(sections)
    if not d:
        return {"ok": False, "verdict": "محتاج نوع المستند"}
    if not ss:
        return {"ok": False, "verdict": "محتاج أقسام المستند"}
    lang = _w(language)
    return {"ok": True, "doc_type": d, "sections": ss, "language": lang,
            "rule": "الترويسة والتوقيع والتاريخ تفضل زي ما هي",
            "verdict": f"{d}: {len(ss)} قسم" + (f" للغة {lang}" if lang else "")}


def dialect_compare(word: str, dialects) -> dict:
    """٥١٧: مقارن اللهجات — اللفظ نفسه في أكتر من لهجة."""
    w = _w(word)
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    rows = []
    for d in dialects or []:
        if isinstance(d, dict) and _w(d.get("dialect")) and _w(d.get("form")):
            rows.append({"dialect": _w(d.get("dialect")), "form": _w(d.get("form"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج أشكال الكلمة في اللهجات"}
    return {"ok": True, "word": w, "forms": rows,
            "verdict": f"{w} في {len(rows)} لهجة"}


def formal_foreign_letter(purpose: str, language: str, tone: str = "رسمي") -> dict:
    """٥١٨: محرر الرسائل الرسمية الأجنبية — الغرض واللغة والتون."""
    p, l = _w(purpose), _w(language)
    if not p or not l:
        return {"ok": False, "verdict": "محتاج غرض الرسالة ولغتها"}
    t = _w(tone) or "رسمي"
    return {"ok": True, "purpose": p, "language": l, "tone": t,
            "parts": ["تحية رسمية", "الغرض في سطرين", "طلب واضح", "خاتمة وتوقيع"],
            "verdict": f"رسالة {t} بـ{l} في ٤ أجزاء"}


def cultural_term(term: str, context: str = "") -> dict:
    """٥١٩: مترجم المصطلح الثقافي — بلا سياق مفيش ترجمة موثوقة."""
    t = _w(term)
    if not t:
        return {"ok": False, "verdict": "محتاج المصطلح"}
    c = _w(context)
    if not c:
        return {"ok": True, "translatable": False,
                "verdict": "المصطلح ثقافي — محتاج سياق قبل الترجمة"}
    return {"ok": True, "translatable": True, "term": t, "context": c,
            "verdict": "المصطلح بسياقه — الترجمة تبقى بالمعنى مش حرفي"}


def bilingual_summary(text: str, target_language: str) -> dict:
    """٥٢٠: التلخيص ثنائي اللغة — ملخص باللغة المطلوبة بنفس النقاط."""
    t = _w(text)
    l = _w(target_language)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    if not l:
        return {"ok": False, "verdict": "محتاج اللغة الهدف"}
    points = [s.strip() for s in re.split(r"[.،؛]", t) if s.strip()][:5]
    return {"ok": True, "language": l, "points": points,
            "verdict": f"ملخص من {len(points)} نقطة باللغة {l}"}


def shared_roots(word: str, root: str = "") -> dict:
    """٥٢١: قاموس الجذور — الجذر لازم يتحقق، مش يخترع."""
    w = _w(word)
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    r = _w(root)
    if not r:
        return {"ok": True, "known": False,
                "verdict": "جذر الكلمة مش متحقق عندي — مش هخترعه"}
    return {"ok": True, "known": True, "word": w, "root": r,
            "verdict": f"{w} من الجذر {r}"}


def pronunciation_compare(word: str, languages) -> dict:
    """٥٢٢: مراجع النطق المقارن — النطق في أكتر من لغة."""
    w = _w(word)
    ls = _list(languages)
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    if not ls:
        return {"ok": False, "verdict": "محتاج اللغات المقارنة"}
    return {"ok": True, "word": w, "languages": ls,
            "verdict": f"مقارنة نطق {w} في {len(ls)} لغة"}


def international_email(purpose: str, country: str = "") -> dict:
    """٥٢٣: البريد الدولي — التون والعنوان والوقت المناسب."""
    p = _w(purpose)
    if not p:
        return {"ok": False, "verdict": "محتاج غرض البريد"}
    c = _w(country)
    return {"ok": True, "purpose": p, "country": c,
            "checklist": ["تحية مناسبة للبلد", "جملة تعريف قصيرة", "طلب واحد واضح"],
            "verdict": "بريد دولي في ٣ خطوات" + (f" لـ{c}" if c else "")}


def abbreviation(abbr: str) -> dict:
    """٥٢٤: الاختصارات الأجنبية — من جدول محدود، وبره الجدول «مش متأكد»."""
    a = _w(abbr).upper()
    if not a:
        return {"ok": False, "verdict": "محتاج الاختصار"}
    if a not in ABBR:
        return {"ok": True, "known": False, "table_size": len(ABBR),
                "verdict": "الاختصار بره الجدول المحدود — مش هخترع معناه"}
    return {"ok": True, "known": True, "abbr": a, "meaning": ABBR[a],
            "verdict": f"{a} = {ABBR[a]}"}


def creative_translation(source: str, target: str, style: str = "أدبي") -> dict:
    """٥٢٥: الترجمة الإبداعية — المعنى والإحساس، مع ملاحظة إنها مش حرفية."""
    s, t = _w(source), _w(target)
    if not s or not t:
        return {"ok": False, "verdict": "محتاج النص الأصلي والترجمة"}
    st = _w(style) or "أدبي"
    return {"ok": True, "source": s, "target": t, "style": st,
            "rule": "الترجمة الإبداعية مش حرفية — والفرق يتقال",
            "verdict": f"ترجمة {st} جاهزة للمراجعة"}


def daily_dialogue_phrase(phrase: str, situation: str = "") -> dict:
    """٥٢٦: الحوار اليومي — العبارة في موقفها."""
    p = _w(phrase)
    if not p:
        return {"ok": False, "verdict": "محتاج العبارة"}
    s = _w(situation)
    if not s:
        return {"ok": True, "phrase": p,
                "verdict": "محتاج الموقف عشان الرد يبقى مناسب"}
    return {"ok": True, "phrase": p, "situation": s,
            "verdict": f"عبارة {p} في موقف {s}"}


def writing_styles_compare(styles) -> dict:
    """٥٢٧: مقارنة أساليب الكتابة — أسلوب لكل غرض."""
    ss = _list(styles)
    if not ss:
        return {"ok": False, "verdict": "محتاج الأساليب"}
    table = {"أكاديمي": "دقيق ومراجع", "صحفي": "مباشر وسريع", "أدبي": "تعبيري",
             "رسمي": "مهذب ومختصر"}
    rows = [{"style": s, "best_for": table.get(s, "غير محدد")} for s in ss]
    return {"ok": True, "rows": rows,
            "verdict": f"{len(rows)} أسلوب بمجال استخدامه"}


def academic_terms(terms) -> dict:
    """٥٢٨: المصطلحات الجامعية — مصطلح ومقابله الشائع."""
    rows = []
    for t in terms or []:
        if isinstance(t, dict) and _w(t.get("term")):
            rows.append({"term": _w(t.get("term")), "plain": _w(t.get("plain"))})
    if not rows:
        return {"ok": False, "verdict": "محتاج مصطلحات جامعية"}
    return {"ok": True, "terms": rows,
            "verdict": f"{len(rows)} مصطلح جامعي بمقابله"}


def sensitive_translation(text: str, audience: str = "") -> dict:
    """٥٢٩: الترجمة الحساسة — أي حساسية تتقال قبل النشر."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    risk = [w for w in ("دين", "سياسة", "مذهب", "طائفة", "جنس") if w in t]
    a = _w(audience)
    if risk and not a:
        return {"ok": True, "safe": False, "risk": risk,
                "verdict": "النص فيه حساسية — محتاج تحديد الجمهور قبل الترجمة"}
    return {"ok": True, "safe": (not risk) or bool(a), "risk": risk, "audience": a,
            "verdict": ("آمن للترجمة" if not risk else f"حساس — يراجع لجمهور {a}")}


def code_switch(text: str) -> dict:
    """٥٣٠: التبديل اللغوي — إمتى نغيّر لغة الشرح."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    latin = len(re.findall(r"[A-Za-z]", t))
    arabic = len(re.findall(r"[\u0621-\u064A]", t))
    total = latin + arabic
    if not total:
        return {"ok": False, "verdict": "النص مفيهوش حروف"}
    share = round(100 * latin / total)
    return {"ok": True, "latin_pct": share,
            "switch": share >= 60,
            "verdict": (f"{share}٪ إنجليزي — نكمل بالإنجليزي" if share >= 60
                        else f"{share}٪ إنجليزي — نكمل بالعربي")}
