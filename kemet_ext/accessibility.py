"""إتاحة المحتوى لقارئ الشاشة وصعوبات القراءة: ترتيب قراءة الرد، تسميات صريحة
للأزرار، وصف صوتي للصور، تنبيه بداية الشاهد، قراءة الجداول كقائمة، ترقيم الخيارات،
وصف صورة الطالب قبل حلها، توضيح الكلمات المتشابهة، تقسيم الردود الطويلة، تحديد موضع
الإجابة، منع تكرار المقدمة، تقصير الجمل، فصل المتشابهات، وإبراز الكلمات المفتاحية.

بنود دفعة ١١ جيميناي (high): ١٢١٢–١٢٤٤.
"""
from __future__ import annotations

import re

BLOCK_ORDER = {"عنوان": 0, "فرع": 1, "شرح": 2, "شاهد": 3, "سؤال": 4, "إجابة": 5}

AMBIGUOUS_LABELS = ("زر", "⬅", "➡", "✅", "❌", "👍", "🔹", "•")

VERSE_KINDS = {"آية": ("بداية الآية", "نهاية الآية"),
               "حديث": ("بداية الحديث", "نهاية الحديث"),
               "بيت شعر": ("بداية البيت", "نهاية البيت")}

SIMILAR_PAIRS = (("سين", "صاد"), ("تاء", "طاء"), ("ذال", "ظاء"), ("حاء", "هاء"),
                 ("قاف", "كاف"), ("ضاد", "دال"))


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def reading_order(blocks) -> dict:
    """ترتيب قراءة الرد المتدرج: عنوان ثم فرع ثم شرح ثم شاهد (البند ١٢١٢)."""
    rows = list(blocks or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش محتوى"}
    unknown = [r for r in rows if str(r.get("kind")) not in BLOCK_ORDER]
    if unknown:
        return {"ok": False, "verdict": "نوع محتوى غير معروف في الترتيب"}
    ordered = sorted(enumerate(rows), key=lambda p: (BLOCK_ORDER[str(p[1]["kind"])], p[0]))
    out = [r for _, r in ordered]
    return {"ok": True, "order": [str(r["kind"]) for r in out], "blocks": out,
            "verdict": "الترتيب: " + " ← ".join(str(r["kind"]) for r in out)}


def label_buttons(buttons) -> dict:
    """تسميات صريحة لأزرار البوت بدل الرموز الغامضة (البند ١٢١٣)."""
    rows = list(buttons or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش أزرار"}
    fixed, vague = [], []
    for b in rows:
        label = str(b.get("label") or "").strip()
        if not label or label in AMBIGUOUS_LABELS or len(label) < 3:
            vague.append(label or "بلا تسمية")
            fixed.append({"label": str(b.get("action") or "زر بلا وظيفة") + " — اضغط للتنفيذ"})
        else:
            fixed.append({"label": label})
    return {"ok": not vague, "labels": fixed, "vague": vague,
            "verdict": (f"{len(vague)} زر بتسمية غامضة — تتسمّى بوظيفتها" if vague
                        else "كل الأزرار ليها تسمية واضحة")}


def describe_image(image: dict) -> dict:
    """وصف صوتي تلقائي للصور المرفقة بلا نص (البند ١٢١٤)."""
    if not image:
        return {"ok": False, "verdict": "مفيش صورة"}
    if str(image.get("alt") or "").strip():
        return {"ok": True, "alt": str(image["alt"]).strip(), "generated": False,
                "verdict": "الصورة ليها وصف أصلاً"}
    kind = str(image.get("kind") or "صفحة").strip()
    detected = str(image.get("detected") or "").strip()
    if not detected:
        return {"ok": False, "verdict": "مفيش وصف ولا محتوى مقروء — مفيش وصف من غير اختراع"}
    alt = f"{kind} فيها: {detected}"
    return {"ok": True, "alt": alt, "generated": True,
            "verdict": f"وصف صوتي: {alt}"}


def separator_cue(kind: str) -> dict:
    """تنبيه صوتي لبداية ونهاية الشاهد (البند ١٢١٧)."""
    pair = VERSE_KINDS.get(str(kind or "").strip())
    if not pair:
        return {"ok": False, "verdict": "نوع شاهد غير معروف: آية / حديث / بيت شعر"}
    return {"ok": True, "start": pair[0], "end": pair[1],
            "verdict": f"يتقال «{pair[0]}» قبل و«{pair[1]}» بعد"}


def table_to_list(rows) -> dict:
    """قراءة الجداول بصيغة قائمة مسموعة (البند ١٢١٨)."""
    table = list(rows or [])
    if not table:
        return {"ok": False, "verdict": "مفيش جدول"}
    headers = [str(h) for h in (table[0].get("cells") or [])] if isinstance(table[0], dict) else []
    body = table[1:] if headers else table
    if not headers or not body:
        return {"ok": False,
                "verdict": "الجدول بلا صف عناوين أو بلا صفوف — القراءة المسموعة هتتلخبط"}
    lines = []
    for i, row in enumerate(body, start=1):
        cells = [str(c) for c in (row.get("cells") if isinstance(row, dict) else row)]
        pairs = [f"{headers[j]}: {cells[j]}" for j in range(min(len(headers), len(cells)))]
        lines.append(f"صف {i}: " + "، ".join(pairs))
    return {"ok": True, "lines": lines, "count": len(lines),
            "verdict": f"{len(lines)} صف بصيغة قائمة مسموعة"}


def number_options(options) -> dict:
    """ترقيم واضح لخيارات السؤال (البند ١٢٢١)."""
    rows = [str(o) for o in (options or [])]
    if not rows:
        return {"ok": False, "verdict": "مفيش خيارات"}
    numbered = [f"{i + 1}) {o}" for i, o in enumerate(rows)]
    similar = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            if _norm(rows[i]) == _norm(rows[j]):
                similar.append((i + 1, j + 1))
    return {"ok": not similar, "options": numbered, "similar": similar,
            "verdict": ("خيارات مرقّمة كل واحد في سطر" if not similar
                        else f"{len(similar)} خيارين متطابقين — يتصلحوا")}


def describe_student_image(meta: dict) -> dict:
    """وصف محتوى صورة الطالب قبل حلها (البند ١٢٢٢)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش صورة من الطالب"}
    parts = []
    if meta.get("kind"):
        parts.append(str(meta["kind"]))
    if meta.get("subject"):
        parts.append("مادة " + str(meta["subject"]))
    if meta.get("text_detected"):
        parts.append("فيها نص مقروء")
    if meta.get("question_count"):
        parts.append(f"{int(meta['question_count'])} سؤال")
    if not parts:
        return {"ok": False, "verdict": "مش قادر أوصف الصورة — محتاج بيانات أكتر"}
    desc = "، ".join(parts)
    return {"ok": True, "description": f"استلمت {desc}",
            "verdict": f"قبل الحل: {desc}"}


def distinguish_similar(a: str, b: str) -> dict:
    """توضيح الفرق بين كلمتين متشابهتين في النطق (البند ١٢٣٠)."""
    ka, kb = _norm(a), _norm(b)
    if not ka or not kb:
        return {"ok": False, "verdict": "محتاج كلمتين"}
    if ka == kb:
        return {"ok": False, "verdict": "الكلمتين متطابقتين — مفيش فرق يتوضح"}
    pairs = [(x, y) for x, y in SIMILAR_PAIRS
             if (x in str(a) and y in str(b)) or (y in str(a) and x in str(b))]
    if not pairs:
        return {"ok": True, "difference": "الكلمتين مختلفتين في الحروف",
                "verdict": "مفيش زوج حروف متقارب — الفرق في اللفظ نفسه"}
    notes = [f"{x} مش {y}" for x, y in pairs]
    return {"ok": True, "difference": "، ".join(notes), "pairs": pairs,
            "verdict": "الفرق: " + "، ".join(notes)}


def split_long(text: str, max_words: int = 25) -> dict:
    """تقسيم الرد الطويل لنقاط توقف للاستماع (البند ١٢٣١)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    words = body.split()
    max_words = max(5, int(max_words))
    chunks, current = [], []
    for w in words:
        current.append(w)
        at_pause = w.endswith((".", "؟", "!", "،", ":", "؛"))
        # بنوقف عند علامة وقفة بعد الحد الأدنى، أو عند الحد الأقصى مهما كان
        if len(current) >= max_words:
            chunks.append(" ".join(current))
            current = []
        elif at_pause and len(current) >= max(4, max_words // 2):
            chunks.append(" ".join(current))
            current = []
    if current:
        if chunks and len(current) < 5:
            chunks[-1] += " " + " ".join(current)
        else:
            chunks.append(" ".join(current))
    return {"ok": True, "chunks": chunks, "count": len(chunks),
            "verdict": f"{len(chunks)} جزء — كل جزء وقفة استماع"}


def locate_answer(text: str, answer: str) -> dict:
    """تحديد موضع الإجابة داخل الفقرة بوضوح (البند ١٢٣٤)."""
    body = str(text or "")
    ans = str(answer or "").strip()
    if not body.strip() or not ans:
        return {"ok": False, "verdict": "محتاج نص وإجابة"}
    if _norm(ans) not in _norm(body):
        return {"ok": False, "verdict": "الإجابة مش موجودة في النص"}
    rest = body.replace(ans, "").strip()
    return {"ok": True, "text": f"الإجابة: {ans}\n{rest}".strip(),
            "first": True,
            "verdict": "الإجابة بقت أول حاجة في الرد"}


def strip_repeated_intro(text: str, intro: str = "") -> dict:
    """تجنب تكرار نفس العبارة التمهيدية (البند ١٢٣٩)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    target = str(intro or "").strip()
    removed = 0
    if target:
        while _norm(body).startswith(_norm(target)):
            body = body[len(target):].strip(" ،.:\n")
            removed += 1
    else:
        lines = [l for l in body.splitlines() if l.strip()]
        if len(lines) > 1:
            first = _norm(lines[0])
            while lines and _norm(lines[0]) == first:
                lines.pop(0)
                removed += 1
            body = "\n".join(lines).strip()
    return {"ok": True, "text": body, "removed": removed,
            "verdict": (f"اتشالت {removed} مقدمة مكررة" if removed else "مفيش مقدمة مكررة")}


def shorten_sentences(text: str, max_words: int = 12) -> dict:
    """تقسيم الفقرات الطويلة لجمل قصيرة (البند ١٢٤٢)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    max_words = max(4, int(max_words))
    sentences = [s.strip() for s in re.split(r"[.؟!\n]+", body) if s.strip()]
    out = []
    for s in sentences:
        words = s.split()
        while len(words) > max_words:
            cut = words[:max_words]
            out.append(" ".join(cut) + " …")
            words = words[max_words:]
        if words:
            out.append(" ".join(words))
    return {"ok": True, "sentences": out, "count": len(out),
            "verdict": f"{len(out)} جملة قصيرة (حد {max_words} كلمة)"}


def separate_similar_words(text: str, pairs=None) -> dict:
    """فصل الكلمات المتشابهة بصريًا في الجملة (البند ١٢٤٣)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    rows = pairs or SIMILAR_PAIRS
    hits = []
    for a, b in rows:
        if a in body and b in body:
            hits.append(f"{a}/{b}")
    if not hits:
        return {"ok": True, "text": body, "hits": [],
                "verdict": "مفيش حروف متشابهة متجاورة في الجملة"}
    return {"ok": False, "hits": hits,
            "verdict": "الجملة فيها حروف متشابهة مع بعض: " + "، ".join(hits) +
                       " — يتفصلوا أو يتكتبوا في سطرين"}


def highlight_keywords(stem: str, keywords) -> dict:
    """إبراز الكلمات المفتاحية في السؤال قبل الإجابة (البند ١٢٤٤)."""
    body = str(stem or "")
    words = [str(k) for k in (keywords or []) if str(k).strip()]
    if not body.strip():
        return {"ok": False, "verdict": "مفيش سؤال"}
    if not words:
        return {"ok": False, "verdict": "مفيش كلمات مفتاحية محددة"}
    marked = body
    found = []
    for w in words:
        if _norm(w) and _norm(w) in _norm(marked):
            marked = re.sub(re.escape(w), f"**{w}**", marked, count=1)
            found.append(w)
    if not found:
        return {"ok": False, "verdict": "مفيش كلمة مفتاحية من اللي اتحددت في السؤال"}
    return {"ok": True, "text": marked, "found": found,
            "verdict": "الكلمات المفتاحية: " + "، ".join(found)}
