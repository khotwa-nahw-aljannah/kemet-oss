"""قراءة مريحة وصياغة مبسطة: تبسيط مع الحفاظ على المصطلح، خطوة واحدة في الرسالة، إعادة
صياغة مباشرة، فصل القاعدة عن المثال، إبراز النفي والاستثناء، مسافات بين الأسئلة، تعريف
من سطر واحد، جهاز مشترك بين أفراد الأسرة، مقارنة نقطية، منع تكرار الفكرة، نسخة مبسطة
بأمر، وضع ليلي، إبراز النتيجة، ووضوح الصور.

بنود دفعة ١١ جيميناي (high): ١٢٤٥–١٢٧٥.
"""
from __future__ import annotations

import re

COMPLEX_CONNECTIVES = {
    "بالإضافة إلى ذلك": "وكمان",
    "وعليه فإن": "يعني",
    "من ثم": "وبعدها",
    "بالنظر إلى": "بص على",
    "فيما يتعلق بـ": "عن",
    "على النحو التالي": "كده",
    "بناءً على ما سبق": "يعني",
    "بصورة عامة": "عمومًا",
}

NEGATION = ("ليس", "ليست", "لا", "لم", "لن", "غير", "إلا", "ما عدا", "عدا", "بدون")

MAX_LINE_WORDS = 14


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def simplify_keep_term(text: str, terms) -> dict:
    """تبسيط الصياغة مع الحفاظ على المصطلح المقرر (البند ١٢٤٥)."""
    body = str(text or "").strip()
    terms = [str(t) for t in (terms or []) if str(t).strip()]
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    if not terms:
        return {"ok": False, "verdict": "مفيش مصطلحات مقررة — التبسيط ممكن يضيّع المطلوب"}
    out = body
    for complex_word, simple in COMPLEX_CONNECTIVES.items():
        out = out.replace(complex_word, simple)
    out = re.sub(r"\s{2,}", " ", out).strip()
    lost = [t for t in terms if _norm(t) not in _norm(out)]
    return {"ok": not lost, "text": out, "lost_terms": lost,
            "verdict": ("اتّبسط والمصطلحات المقررة موجودة" if not lost
                        else "التبسيط شال مصطلحًا مقررًا: " + "، ".join(lost))}


def one_step(steps, index: int = 1) -> dict:
    """خطوة واحدة في كل رسالة أثناء التدريب (البند ١٢٤٦)."""
    rows = [str(s) for s in (steps or []) if str(s).strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش خطوات"}
    idx = int(index)
    if not 1 <= idx <= len(rows):
        return {"ok": False, "verdict": f"رقم الخطوة لازم يكون بين ١ و{len(rows)}"}
    return {"ok": True, "step": rows[idx - 1], "index": idx, "of": len(rows),
            "next": (idx + 1) if idx < len(rows) else None,
            "verdict": f"خطوة {idx} من {len(rows)} بس — والباقي بعد ما تخلص"}


def rephrase_plain(text: str) -> dict:
    """إعادة صياغة الفقرات الغامضة بلغة قريبة (البند ١٢٤٩)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    out = body
    for complex_word, simple in COMPLEX_CONNECTIVES.items():
        out = out.replace(complex_word, simple)
    sentences = [s.strip() for s in re.split(r"[.؛]+", out) if s.strip()]
    simplified = []
    for s in sentences:
        words = s.split()
        while len(words) > 12:
            simplified.append(" ".join(words[:12]))
            words = words[12:]
        if words:
            simplified.append(" ".join(words))
    result = ". ".join(simplified).strip()
    return {"ok": True, "text": result, "before_words": len(body.split()),
            "after_words": len(result.split()),
            "verdict": f"اتصاغت بجمل قصيرة ({len(result.split())} كلمة)"}


def separate_sections(rule: str, example: str) -> dict:
    """فصل الأمثلة التطبيقية عن القاعدة بمسافة واضحة (البند ١٢٥١)."""
    rule, example = str(rule or "").strip(), str(example or "").strip()
    if not rule or not example:
        return {"ok": False, "verdict": "محتاج القاعدة والمثال"}
    return {"ok": True, "text": f"{rule}\n\nمثال: {example}",
            "verdict": "القاعدة والمثال اتفصلوا بسطر فاضي"}


def highlight_negation(stem: str) -> dict:
    """إبراز أدوات النفي والاستثناء في السؤال (البند ١٢٥٣)."""
    body = str(stem or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش سؤال"}
    found = []
    marked = body
    for word in NEGATION:
        pattern = r"(?:^|[\s،.:؛])(" + re.escape(word) + r")(?![\u0621-\u064a])"
        if re.search(pattern, marked):
            marked = re.sub(pattern, lambda m: " «" + m.group(1) + "» ", marked)
            found.append(word)
    if not found:
        return {"ok": True, "text": body, "found": [],
                "verdict": "مفيش نفي أو استثناء في السؤال"}
    return {"ok": True, "text": marked, "found": found,
            "verdict": "النفي والاستثناء باينين: " + "، ".join(found)}


def space_questions(questions) -> dict:
    """مسافة فاصلة بين الأسئلة المتعددة في الرد (البند ١٢٥٧)."""
    rows = [str(q).strip() for q in (questions or []) if str(q).strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش أسئلة"}
    if len(rows) == 1:
        return {"ok": True, "text": rows[0], "count": 1, "verdict": "سؤال واحد — مفيش فصل مطلوب"}
    numbered = [f"{i + 1}) {q}" for i, q in enumerate(rows)]
    return {"ok": True, "text": "\n\n".join(numbered), "count": len(rows),
            "verdict": f"{len(rows)} أسئلة مفصولة بسطر فاضي ومرقّمة"}


def one_line_definition(term: str, definition: str) -> dict:
    """تعريف قصير من سطر واحد للمصطلح الجديد (البند ١٢٥٨)."""
    term = str(term or "").strip()
    body = str(definition or "").strip()
    if not term or not body:
        return {"ok": False, "verdict": "محتاج المصطلح وتعريفه"}
    words = body.split()
    short = " ".join(words[:MAX_LINE_WORDS])
    if len(words) > MAX_LINE_WORDS:
        short += " …"
    return {"ok": True, "text": f"{term}: {short}", "trimmed": len(words) > MAX_LINE_WORDS,
            "verdict": f"تعريف {term} في سطر واحد"}


def shared_device(state) -> dict:
    """تسهيل المتابعة على جهاز مشترك بين أفراد الأسرة (البند ١٢٦٢)."""
    if not state:
        return {"ok": False, "verdict": "مفيش حالة جهاز"}
    active = str(state.get("active_student") or "").strip()
    if not active:
        return {"ok": False, "blocked": True,
                "verdict": "مفيش طالب نشط محدد — ممكن تظهر بيانات حد تاني على الجهاز المشترك"}
    steps = [f"الجهاز شغال على حساب {active}", "إغلاق الجلسة بعد المذاكرة",
             "كل طالب يفتح حسابه بنفسه"]
    return {"ok": True, "active_student": active, "steps": steps,
            "verdict": f"الجلسة محصورة في {active} — مفيش خلط على الجهاز المشترك"}


def bullet_comparison(a: dict, b: dict) -> dict:
    """مقارنة نقطية واضحة بدل الفقرات المتداخلة (البند ١٢٦٦)."""
    left = [str(x) for x in ((a or {}).get("points") or []) if str(x).strip()]
    right = [str(x) for x in ((b or {}).get("points") or []) if str(x).strip()]
    if not left or not right:
        return {"ok": False, "verdict": "محتاج نقاط الطرفين"}
    lines = [f"{(a or {}).get('name', 'الأول')}:"] + [f"• {p}" for p in left]
    lines.append("")
    lines.append(f"{(b or {}).get('name', 'التاني')}:")
    lines += [f"• {p}" for p in right]
    return {"ok": True, "text": "\n".join(lines), "left": len(left), "right": len(right),
            "verdict": f"مقارنة نقطية: {len(left)} نقطة مقابل {len(right)}"}


def drop_repeated_ideas(text: str) -> dict:
    """تجنب تكرار نفس الفكرة بصياغات متقاربة (البند ١٢٦٩)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    sentences = [s.strip() for s in re.split(r"[.؛\n]+", body) if s.strip()]
    kept, seen = [], []
    for s in sentences:
        key = set(_norm(s).split())
        if not key:
            continue
        if any(len(key & k) / max(1, len(key | k)) >= 0.6 for k in seen):
            continue
        seen.append(key)
        kept.append(s)
    removed = len(sentences) - len(kept)
    return {"ok": True, "text": ". ".join(kept), "removed": removed,
            "verdict": (f"اتشال {removed} تكرار" if removed else "مفيش تكرار في الرد")}


def simpler_version(text: str, terms=None) -> dict:
    """نسخة مبسطة جدًا بأمر واحد (البند ١٢٧٠)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص يتبسط"}
    base = rephrase_plain(body)
    if not base["ok"]:
        return base
    result = base["text"]
    if terms:
        guard = simplify_keep_term(result, terms)
        result = guard["text"]
    return {"ok": True, "text": result, "trigger": "بسّط",
            "verdict": "نسخة مبسطة جاهزة على أمر «بسّط»"}


def night_mode(settings) -> dict:
    """وضع ليلي مريح للعين دون سطوع زائد (البند ١٢٧٢)."""
    cfg = dict(settings or {})
    if not cfg:
        return {"ok": False, "verdict": "مفيش إعدادات شاشة"}
    brightness = float(cfg.get("brightness", 1.0))
    contrast = float(cfg.get("contrast", 1.0))
    problems = []
    if brightness > 0.6:
        problems.append("السطوع عالي")
    if contrast > 0.9:
        problems.append("التباين قاسي")
    if problems:
        return {"ok": False, "problems": problems,
                "suggested": {"brightness": 0.4, "contrast": 0.75},
                "verdict": "الوضع الليلي محتاج تخفيف: " + "، ".join(problems)}
    return {"ok": True, "verdict": "الوضع الليلي مريح للعين"}


def emphasize_result(text: str, result: str) -> dict:
    """تكبير الأرقام والنتائج المهمة بصياغة بارزة (البند ١٢٧٤)."""
    body = str(text or "")
    res = str(result or "").strip()
    if not body.strip() or not res:
        return {"ok": False, "verdict": "محتاج النص والنتيجة"}
    if _norm(res) not in _norm(body):
        return {"ok": False, "verdict": "النتيجة مش موجودة في النص"}
    out = body.replace(res, f"**{res}**")
    return {"ok": True, "text": out, "verdict": f"النتيجة «{res}» بقت بارزة"}


def image_clarity(width: int, detail_level: str = "متوسط") -> dict:
    """وضوح الصور والرسوم على شاشة صغيرة (البند ١٢٧٥)."""
    width = int(width)
    if width <= 0:
        return {"ok": False, "verdict": "عرض الصورة غير صالح"}
    detail = str(detail_level or "").strip()
    if detail not in ("قليل", "متوسط", "كثير"):
        return {"ok": False, "verdict": "مستوى التفاصيل لازم يكون قليل/متوسط/كثير"}
    if width < 600 and detail == "كثير":
        return {"ok": False, "problem": "تفاصيل كتير على شاشة صغيرة",
                "fix": "قسّم الرسم أو بسّط التفاصيل",
                "verdict": "الرسم هيتلخبط على شاشة {0}px".format(width)}
    return {"ok": True, "verdict": f"الرسم واضح على عرض {width}px بتفاصيل {detail}"}
