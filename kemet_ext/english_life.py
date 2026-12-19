"""إنجليزي الحياة اليومية (chatgpt 17، ٣٣ بندًا): أمثلة شخصية للكلمات، ميزان الرسمية،
تعريف إنجليزي، محاكاة مكالمة وشراء وموعد، تصحيح سوء الفهم، جمل بديلة، جملة طويلة،
افتتاحية وخاتمة، بساطة الكتابة، درجات التأكيد، الترجمة حسب الجمهور، ثبات المصطلح،
نبرة الكاتب، عنوان القطعة، وظيفة المثال، حقيقة مقابل توقع، أدوات الوصل، المشتقات،
المقارنة، حروف الجر المكانية، السببية، الاختصارات، التحيات، التعبيرات المختصرة،
الإنجليزية المتكلفة، أسلوب الدردشة، الطلب المهذب، الأمريكي والبريطاني، وصل الكلام، واللهجة.

مكمّل لـ`english_*` (قواعد، مفردات، ترجمة، كتابة، صوتيات، محادثة) — المتداخل مسجّل هناك.
"""
from __future__ import annotations

import re

_ABBR = {"lol": "laughing out loud", "brb": "be right back", "idk": "I don't know",
         "asap": "as soon as possible", "btw": "by the way", "tbh": "to be honest"}
_CONTRACTIONS = {"I am": "I'm", "do not": "don't", "cannot": "can't", "will not": "won't",
                 "it is": "it's", "they are": "they're"}
_VARIANTS = {"colour": "color", "centre": "center", "flat": "apartment",
             "lorry": "truck", "football": "soccer"}
_PLACE = {"مدينة/شارع": "in", "سطح": "on", "نقطة محددة": "at"}


def _w(t) -> str:
    return re.sub(r"\s+", " ", str(t or "")).strip()


def personal_example(word: str, example: str = "") -> dict:
    """٢٢٥٦: قاموس الأمثلة الشخصية — كلمة مربوطة بمثال يسهل تذكره."""
    w = _w(word)
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    e = _w(example)
    if not e:
        return {"ok": False, "verdict": f"«{w}» محتاجة مثال من حياتك — إيه الموقف اللي تفتكره؟"}
    return {"ok": True, "word": w, "example": e, "verdict": f"«{w}» مربوطة بمثال شخصي"}


def formality_balance(text: str, context: str) -> dict:
    """٢٢٥٩: ميزان الرسمية — كلام رسمي في حوار يومي أو العكس."""
    t, c = _w(text), _w(context)
    if not t or not c:
        return {"ok": False, "verdict": "محتاج النص والسياق"}
    formal_words = ("furthermore", "hereby", "pursuant", "kindly")
    casual_words = ("gonna", "wanna", "yeah", "mate")
    is_formal = any(x in t.lower() for x in formal_words)
    is_casual = any(x in t.lower() for x in casual_words)
    if c in ("حوار يومي", "دردشة") and is_formal:
        return {"ok": False, "verdict": "كلام رسمي في حوار يومي — بسّطه"}
    if c in ("رسالة رسمية", "إيميل عمل") and is_casual:
        return {"ok": False, "verdict": "كلام عامي في سياق رسمي — ارسمه"}
    return {"ok": True, "verdict": f"المستوى مناسب لـ{c}"}


def english_definition(word: str, definition: str = "", simple: bool = True) -> dict:
    """٢٢٦١: صياغة تعريف إنجليزي واضح."""
    w = _w(word)
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    d = _w(definition)
    if not d:
        return {"ok": False, "pattern": f"{w} is a/an … that …", "verdict": "محتاج تعريفًا بالقالب"}
    long_words = [x for x in d.split() if len(x) > 12]
    if simple and long_words:
        return {"ok": False, "long_words": long_words,
                "verdict": "التعريف فيه كلمات طويلة — بسّطه"}
    return {"ok": True, "definition": d, "verdict": "تعريف واضح"}


def phone_call_style(phrases) -> dict:
    """٢٢٦٩: أسلوب المكالمة الهاتفية."""
    ps = [_w(p) for p in (phrases or []) if _w(p)]
    if not ps:
        return {"ok": False, "verdict": "محتاج عبارات المكالمة"}
    needed = ("hello", "could i speak", "hold on", "goodbye")
    missing = [n for n in needed if not any(n in p.lower() for p in ps)]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"ناقص عبارات: {'، '.join(missing)}" if missing
                        else "عبارات المكالمة كاملة")}


def shopping_dialogue(answered, questions=("how much", "what size", "can i pay")) -> dict:
    """٢٢٧٠: محادثة شراء — أسئلة البائع والاختيار."""
    a = {_w(x).lower() for x in (answered or []) if _w(x)}
    qs = [_w(q).lower() for q in questions if _w(q)]
    missing = [q for q in qs if q not in a]
    return {"ok": not missing, "missing": missing,
            "verdict": (f"أسئلة بلا رد: {'، '.join(missing)}" if missing
                        else "كل أسئلة البائع لها رد")}


def clarify_misunderstanding(statement: str, correction: str = "") -> dict:
    """٢٢٧٩: تصحيح معلومة فهمها الطرف الآخر خطأ."""
    s = _w(statement)
    if not s:
        return {"ok": False, "verdict": "محتاج ما فهمه الطرف الآخر"}
    c = _w(correction)
    if not c:
        return {"ok": False, "pattern": "Actually, I meant … , not …",
                "verdict": "محتاج التصحيح نفسه"}
    return {"ok": True, "correction": c, "verdict": "صيغة تصحيح سوء الفهم جاهزة"}


def appointment_phrases(action: str) -> dict:
    """٢٢٨٢: عبارات تحديد المواعيد وتغييرها."""
    a = _w(action)
    table = {"حجز": "I'd like to book an appointment for …",
             "تغيير": "I need to reschedule my appointment to …",
             "إلغاء": "I'd like to cancel my appointment on …"}
    if a not in table:
        return {"ok": False, "actions": list(table), "verdict": "نوع الإجراء غير معروف"}
    return {"ok": True, "action": a, "phrase": table[a], "verdict": table[a]}


def alternative_sentences(used: str, alternatives) -> dict:
    """٢٢٨٣: جمل بديلة بدل تكرار نفس التعبير."""
    u = _w(used)
    alts = [_w(x) for x in (alternatives or []) if _w(x)]
    if not u:
        return {"ok": False, "verdict": "محتاج الجملة المستخدمة"}
    fresh = [x for x in alts if x != u]
    return {"ok": bool(fresh), "alternatives": fresh,
            "verdict": (f"{len(fresh)} بديل" if fresh else "مفيش بديل — الجملة هتتكرر")}


def long_sentence_check(sentence: str, ideas: int, limit: int = 2) -> dict:
    """٢٢٩٧: جملة طويلة بأفكار صعبة التتبع."""
    s = _w(sentence)
    try:
        i, l = int(ideas), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد الأفكار لازم رقم"}
    if not s:
        return {"ok": False, "verdict": "محتاج الجملة"}
    return {"ok": i <= l, "ideas": i, "words": len(s.split()),
            "verdict": (f"جملة فيها {i} أفكار — اقسمها" if i > l else "جملة واضحة")}


def opening_sentence_check(opening: str, topic: str, paves: bool = True) -> dict:
    """٢٢٩٩: افتتاحية الموضوع — جملة عامة بلا تمهيد."""
    o, t = _w(opening), _w(topic)
    if not o or not t:
        return {"ok": False, "verdict": "محتاج الافتتاحية والموضوع"}
    return {"ok": bool(paves), "opening": o,
            "verdict": ("الافتتاحية بتمهد للموضوع" if paves
                        else "افتتاحية عامة بلا تمهيد — اربطها بالموضوع")}


def closing_sentence_check(closing: str, main_idea: str, summarises: bool = True) -> dict:
    """٢٣٠٠: خاتمة الموضوع."""
    c, m = _w(closing), _w(main_idea)
    if not c or not m:
        return {"ok": False, "verdict": "محتاج الخاتمة والفكرة الأساسية"}
    return {"ok": bool(summarises), "closing": c,
            "verdict": ("الخاتمة بتلخص الفكرة" if summarises
                        else "الخاتمة من غير تلخيص للفكرة الأساسية")}


def simplicity_check(text: str, complex_structures: int, limit: int = 1) -> dict:
    """٢٣٠١: بساطة الكتابة — تراكيب معقدة بلا معنى زيادة."""
    t = _w(text)
    try:
        c, l = int(complex_structures), int(limit)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد التراكيب لازم رقم"}
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    return {"ok": c <= l, "complex": c,
            "verdict": (f"{c} تركيب معقد — بسّط" if c > l else "الكتابة بسيطة")}


def certainty_level(source_strength: str, translated_strength: str) -> dict:
    """٢٣٠٦: درجات التأكيد — ما تقوّيش كلام الأصل ولا تضعّفه."""
    s, t = _w(source_strength), _w(translated_strength)
    levels = ("مؤكد", "محتمل", "ضعيف")
    if s not in levels or t not in levels:
        return {"ok": False, "levels": list(levels), "verdict": "درجة تأكيد غير معروفة"}
    return {"ok": s == t, "source": s, "translation": t,
            "verdict": ("الدرجة محفوظة" if s == t
                        else f"الأصل {s} والترجمة {t} — الدرجة اتغيرت")}


def audience_translation(text: str, audience: str, formal: bool) -> dict:
    """٢٣١٣: الترجمة بحسب الجمهور."""
    t, a = _w(text), _w(audience)
    if not t or not a:
        return {"ok": False, "verdict": "محتاج النص والجمهور"}
    want_formal = a in ("رسمي", "عمل")
    return {"ok": want_formal == bool(formal), "audience": a,
            "verdict": ("المستوى مناسب للجمهور" if want_formal == bool(formal)
                        else f"الجمهور {a} محتاج مستوى {'رسمي' if want_formal else 'بسيط'}")}


def terminology_consistency(pairs) -> dict:
    """٢٣١٤: المصطلح الثابت داخل النص."""
    rows = [r for r in (pairs or []) if isinstance(r, dict)]
    if not rows:
        return {"ok": False, "verdict": "مفيش مصطلحات مسجلة"}
    terms = {}
    for r in rows:
        src = _w(r.get("source"))
        if src:
            terms.setdefault(src, set()).add(_w(r.get("target")))
    bad = {k: sorted(v) for k, v in terms.items() if len(v) > 1}
    return {"ok": not bad, "inconsistent": bad,
            "verdict": (f"{len(bad)} مصطلح بأكتر من مقابل" if bad else "المصطلحات ثابتة")}


def author_tone(paragraph: str, tone: str = "", evidence: str = "") -> dict:
    """٢٣١٨: نبرة الكاتب وموقفه."""
    p = _w(paragraph)
    if not p:
        return {"ok": False, "verdict": "محتاج القطعة"}
    t = _w(tone)
    if not t:
        return {"ok": False, "verdict": "محتاج تحديد نبرة الكاتب (مؤيد/معارض/محايد/ساخر)"}
    e = _w(evidence)
    if not e:
        return {"ok": False, "verdict": f"النبرة «{t}» محتاجة دليل من النص"}
    return {"ok": True, "tone": t, "evidence": e, "verdict": f"النبرة {t} بدليلها"}


def title_fit(title: str, passage_idea: str) -> dict:
    """٢٣٢٠: عنوان القطعة — واسع أو ضيق."""
    t, p = _w(title), _w(passage_idea)
    if not t or not p:
        return {"ok": False, "verdict": "محتاج العنوان وفكرة القطعة"}
    shared = [w for w in t.split() if len(w) > 3 and w in p]
    if not shared:
        return {"ok": False, "verdict": "العنوان مش من فكرة القطعة — إما واسع أو بعيد"}
    return {"ok": True, "title": t, "verdict": "العنوان يمثل الفكرة"}


def example_function(example: str, purpose: str = "") -> dict:
    """٢٣٢٢: وظيفة المثال في القطعة."""
    e = _w(example)
    if not e:
        return {"ok": False, "verdict": "محتاج المثال"}
    p = _w(purpose)
    if not p:
        return {"ok": False, "purposes": ["توضيح", "إثبات", "تبسيط", "استثناء"],
                "verdict": "محتاج وظيفة المثال — ليه الكاتب أورده؟"}
    return {"ok": True, "example": e, "purpose": p, "verdict": f"وظيفة المثال: {p}"}


def fact_vs_prediction(sentences, labels) -> dict:
    """٢٣٣٢: حقيقة أكدها الكاتب مقابل توقع مستقبلي."""
    ss = [_w(s) for s in (sentences or []) if _w(s)]
    ls = [_w(l) for l in (labels or []) if _w(l)]
    if not ss or len(ss) != len(ls):
        return {"ok": False, "verdict": "محتاج الجمل وتصنيف كل جملة"}
    bad = [l for l in ls if l not in ("حقيقة", "توقع")]
    if bad:
        return {"ok": False, "verdict": f"تصنيف غير معروف: {'، '.join(bad)}"}
    return {"ok": True, "facts": ls.count("حقيقة"), "predictions": ls.count("توقع"),
            "verdict": f"{ls.count('حقيقة')} حقيقة و{ls.count('توقع')} توقع"}


def connectors_choice(relation: str, connector: str) -> dict:
    """٢٣٣٩: أدوات وصل الجمل ووظيفة كل واحدة."""
    table = {"سبب": ("because", "since", "as"),
             "نتيجة": ("so", "therefore", "as a result"),
             "تضاد": ("but", "however", "although"),
             "إضافة": ("and", "moreover", "in addition")}
    r, c = _w(relation), _w(connector).lower()
    if r not in table:
        return {"ok": False, "relations": list(table), "verdict": "علاقة غير معروفة"}
    ok = c in table[r]
    return {"ok": ok, "relation": r, "connector": c, "allowed": list(table[r]),
            "verdict": (f"«{c}» مناسبة لعلاقة {r}" if ok
                        else f"«{c}» مش لعلاقة {r} — المناسب: {'، '.join(table[r])}")}


def participle_check(form: str, function: str) -> dict:
    """٢٣٤٠: الفعل ومشتقاته — اسم الفاعل مقابل غيره."""
    table = {"اسم فاعل": "-ing (active)", "اسم مفعول": "-ed/-en (passive)",
             "مصدر": "to + verb / -ing as noun"}
    f, fn = _w(form), _w(function)
    if fn not in table:
        return {"ok": False, "functions": list(table), "verdict": "وظيفة غير معروفة"}
    return {"ok": True, "form": f, "function": fn, "pattern": table[fn],
            "verdict": f"{fn}: {table[fn]}"}


def comparison_forms(adjective: str, syllables: int) -> dict:
    """٢٣٤٤: صيغ المقارنة والتفضيل حسب طول الصفة."""
    a = _w(adjective)
    try:
        s = int(syllables)
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "عدد المقاطع لازم رقم"}
    if not a:
        return {"ok": False, "verdict": "محتاج الصفة"}
    if s < 1:
        return {"ok": False, "verdict": "عدد المقاطع لازم موجب"}
    if s == 1:
        return {"ok": True, "comparative": a + "er", "superlative": a + "est",
                "verdict": f"مقطع واحد: {a}er / {a}est"}
    return {"ok": True, "comparative": "more " + a, "superlative": "most " + a,
            "verdict": f"{s} مقاطع: more {a} / most {a}"}


def place_preposition(place_type: str, prep: str = "") -> dict:
    """٢٣٤٨: in / on / at للمكان."""
    p = _w(prep).lower()
    pt = _w(place_type)
    if pt not in _PLACE:
        return {"ok": False, "types": list(_PLACE), "verdict": "نوع المكان غير معروف"}
    want = _PLACE[pt]
    if not p:
        return {"ok": False, "answer": want, "verdict": f"{pt} → {want}"}
    return {"ok": p == want, "place": pt, "correct": want,
            "verdict": (f"{want} صح" if p == want else f"{pt} بتاخد {want} مش {p}")}


def cause_effect_forms(relation: str, form: str) -> dict:
    """٢٣٥٠: تراكيب السبب والنتيجة."""
    table = {"سبب": ("because of", "due to", "owing to"),
             "نتيجة": ("so", "therefore", "as a result")}
    r, f = _w(relation), _w(form).lower()
    if r not in table:
        return {"ok": False, "relations": list(table), "verdict": "علاقة غير معروفة"}
    ok = f in table[r]
    return {"ok": ok, "relation": r, "form": f, "allowed": list(table[r]),
            "verdict": (f"«{f}» مناسبة" if ok else f"«{f}» مش لعلاقة {r}")}


def abbreviation_expand(abbr: str) -> dict:
    """٢٣٦١: الاختصارات في الرسائل الإنجليزية."""
    a = _w(abbr).lower()
    if not a:
        return {"ok": False, "verdict": "محتاج الاختصار"}
    if a in _ABBR:
        return {"ok": True, "abbr": a, "meaning": _ABBR[a], "verdict": f"{a} = {_ABBR[a]}"}
    return {"ok": False, "known": list(_ABBR),
            "verdict": f"«{a}» مش من الاختصارات المعروفة — اسأل صاحبه"}


def greetings_real_vs_book(greeting: str, context: str) -> dict:
    """٢٣٦٤: التحيات الواقعية مقابل المدرسية."""
    g, c = _w(greeting), _w(context)
    if not g or not c:
        return {"ok": False, "verdict": "محتاج التحية والسياق"}
    bookish = ("how do you do", "good day")
    if c in ("أصدقاء", "دردشة") and g.lower() in bookish:
        return {"ok": False, "verdict": f"«{g}» تحية كتابية — استخدم hi/hey مع الأصدقاء"}
    return {"ok": True, "greeting": g, "verdict": "التحية مناسبة للسياق"}


def contractions(form: str) -> dict:
    """٢٣٦٦: التعبيرات المختصرة في الكلام."""
    f = _w(form)
    if not f:
        return {"ok": False, "verdict": "محتاج العبارة"}
    low = f.lower()
    for full, short in _CONTRACTIONS.items():
        if low == full.lower():
            return {"ok": True, "form": f, "contracted": short, "verdict": f"{full} → {short}"}
        if low == short:
            return {"ok": True, "form": f, "full": full, "verdict": f"{short} = {full}"}
    return {"ok": False, "verdict": "مش من التعبيرات المختصرة المعروفة"}


def pretentious_english(text: str, simple: str = "") -> dict:
    """٢٣٦٧: الإنجليزية المتكلفة في رد يومي."""
    t = _w(text)
    if not t:
        return {"ok": False, "verdict": "محتاج النص"}
    heavy = ("furthermore", "nevertheless", "commence", "utilize")
    hit = [x for x in heavy if x in t.lower()]
    if not hit:
        return {"ok": True, "verdict": "الأسلوب بسيط"}
    s = _w(simple)
    if not s:
        return {"ok": False, "heavy": hit, "verdict": f"كلمات متكلفة: {'، '.join(hit)} — بسّطها"}
    return {"ok": True, "heavy": hit, "simple": s, "verdict": f"بديل أبسط: {s}"}


def chat_style(message: str, context: str) -> dict:
    """٢٣٦٨: أسلوب المحادثات النصية اليومية."""
    m, c = _w(message), _w(context)
    if not m or not c:
        return {"ok": False, "verdict": "محتاج الرسالة والسياق"}
    if c in ("دردشة", "أصدقاء") and len(m.split()) > 30:
        return {"ok": False, "verdict": "رسالة طويلة جدًا للدردشة — اقصرها"}
    return {"ok": True, "verdict": "أسلوب مناسب للسياق"}


def polite_request(request: str, polite: bool = False) -> dict:
    """٢٣٦٩: الطلب المهذب مقابل المباشر."""
    r = _w(request)
    if not r:
        return {"ok": False, "verdict": "محتاج الطلب"}
    if not polite:
        return {"ok": False, "polite": "Could you please …?",
                "verdict": "طلب مباشر — النسخة المهذبة: Could you please …?"}
    return {"ok": True, "request": r, "verdict": "صيغة مهذبة"}


def us_uk_variant(word: str) -> dict:
    """٢٣٧٢: التعبير الأمريكي والبريطاني."""
    w = _w(word).lower()
    if not w:
        return {"ok": False, "verdict": "محتاج الكلمة"}
    if w in _VARIANTS:
        return {"ok": True, "word": w, "other": _VARIANTS[w],
                "verdict": f"{w} ↔ {_VARIANTS[w]} (أمريكي/بريطاني)"}
    return {"ok": True, "word": w, "other": None,
            "verdict": f"«{w}» مش من الأزواج المعروفة — راجع القاموس"}


def linking_speech(words, linked: bool) -> dict:
    """٢٣٨٤: وصل الكلمات في الكلام."""
    ws = [_w(x) for x in (words or []) if _w(x)]
    if len(ws) < 2:
        return {"ok": False, "verdict": "محتاج كلمتين على الأقل"}
    return {"ok": bool(linked), "phrase": " ".join(ws),
            "verdict": ("الكلام موصول" if linked else "الكلمات متقطعة — اربطها في وحدة")}


def dialect_pronunciation(word: str, dialect: str, variant: str = "") -> dict:
    """٢٣٨٧: النطق حسب اللهجة المختارة."""
    w, d, v = _w(word), _w(dialect), _w(variant)
    if not w or not d:
        return {"ok": False, "verdict": "محتاج الكلمة واللهجة"}
    if d not in ("أمريكي", "بريطاني"):
        return {"ok": False, "dialects": ["أمريكي", "بريطاني"], "verdict": "لهجة غير معروفة"}
    if not v:
        return {"ok": False, "verdict": f"محتاج النطق بالنطق {d}"}
    return {"ok": True, "word": w, "dialect": d, "variant": v,
            "rule": "ما تخلطش النطق بين اللهجتين في نفس التدريب",
            "verdict": f"«{w}» بالنطق {d}: {v}"}
