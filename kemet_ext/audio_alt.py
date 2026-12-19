"""البدائل النصية والصوتية: تفريغ الرسائل الصوتية، تحويل الشرح لمقروء أو مسموع، نص بديل
للمحتوى غير النصي، نسخة نصية بجانب المسموع، نطق المصطلحات الصعبة، ملخص رسالة صوتية
طويلة، شيل الرموز من الصوت، تعليم الكلمات غير الواضحة، بديل نصي عند ضعف الشبكة، أخطاء
التشكيل، إبراز الإجابة الصحيحة، ملخص ٣ نقاط، شرح بديل، ربط الخيار بسؤاله، إرشاد صورة
غير واضحة، تنظيم للمسح السريع، إبراز التحذير، تفريغ الأسئلة السريعة، ملخص مقروء للصوت،
شيل التكرار من المسموع، تدقيق الأرقام والأسماء، والتبديل بين المقروء والمسموع.

بنود دفعة ١١ جيميناي (high): ١٣١٢–١٣٦١.
"""
from __future__ import annotations

import re

MODE_STATES = {"هادئ": "مقروء", "شارع": "مسموع", "جهاز مشترك": "مقروء",
               "حركة": "مسموع", "إضاءة ضعيفة": "مسموع"}

SPEECH_SYMBOLS = ("**", "__", "##", "- ", "* ", "|", "`", "> ")

DIACRITICS = ("َ", "ُ", "ِ", "ً", "ٌ", "ٍ", "ْ", "ّ")


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def voice_transcript(text: str) -> dict:
    """نص بديل مكتوب لأي رسالة صوتية (البند ١٣١٢)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش كلام متفَرَّغ"}
    return {"ok": True, "text": body, "chars": len(body),
            "verdict": f"التفريغ جاهز ({len(body)} حرف) — ينفع يتقرا ويتأرشف"}


def to_spoken(text: str) -> dict:
    """تحويل الشرح لصيغة مسموعة بلا رموز (البند ١٣١٣)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    out = body
    for sym in SPEECH_SYMBOLS:
        out = out.replace(sym, " ")
    out = re.sub(r"https?://\S+", " رابط ", out)
    out = re.sub(r"\s{2,}", " ", out).strip()
    return {"ok": True, "text": out, "verdict": "الصيغة المسموعة جاهزة بلا رموز ولا روابط"}


def to_readable(text: str) -> dict:
    """تحويل الشرح لصيغة مقروءة منظمة (البند ١٣١٣)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    sentences = [s.strip() for s in re.split(r"[.؛\n]+", body) if s.strip()]
    numbered = [f"{i + 1}. {s}" for i, s in enumerate(sentences)]
    return {"ok": True, "text": "\n".join(numbered), "count": len(numbered),
            "verdict": f"{len(numbered)} سطر مقروء منظم"}


def alt_text_for_nontext(item: dict) -> dict:
    """نص بديل واضح لأي محتوى غير نصي (البند ١٣١٥)."""
    if not item:
        return {"ok": False, "verdict": "مفيش محتوى"}
    if str(item.get("alt") or "").strip():
        return {"ok": True, "alt": str(item["alt"]).strip(), "generated": False,
                "verdict": "النص البديل موجود"}
    kind = str(item.get("kind") or "").strip()
    detected = str(item.get("detected") or "").strip()
    if not kind or not detected:
        return {"ok": False, "blocked": True,
                "verdict": "مش قادر أكتب نص بديل من غير معرفة نوع المحتوى ومحتواه"}
    return {"ok": True, "alt": f"{kind}: {detected}", "generated": True,
            "verdict": f"نص بديل: {kind}: {detected}"}


def short_text_alongside_audio(script: str) -> dict:
    """نسخة نصية مختصرة بجانب الشرح المسموع (البند ١٣١٨)."""
    body = str(script or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص مسموع"}
    sentences = [s.strip() for s in re.split(r"[.؛\n]+", body) if s.strip()]
    short = " / ".join(" ".join(s.split()[:8]) for s in sentences[:3])
    return {"ok": True, "text": short, "verdict": "نسخة نصية مختصرة جاهزة مع الصوت"}


def pronounce_terms(terms, bank) -> dict:
    """توضيح نطق المصطلحات الصعبة في الصيغ المسموعة (البند ١٣١٩)."""
    rows = [str(t) for t in (terms or []) if str(t).strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش مصطلحات"}
    found, missing = {}, []
    index = {_norm(r.get("term", "")): r.get("pronunciation") for r in (bank or [])}
    for t in rows:
        p = index.get(_norm(t))
        if p:
            found[t] = p
        else:
            missing.append(t)
    if missing:
        return {"ok": False, "blocked": True, "found": found, "missing": missing,
                "verdict": "مفيش نطق مخزون لـ: " + "، ".join(missing)}
    return {"ok": True, "found": found, "verdict": f"نطق {len(found)} مصطلح متوضح"}


def summarize_voice(transcript: str, max_points: int = 3) -> dict:
    """ملخص نصي من رسالة صوتية طويلة (البند ١٣٢١)."""
    body = str(transcript or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش تفريغ"}
    sentences = [s.strip() for s in re.split(r"[.؟؛\n]+", body) if s.strip()]
    if not sentences:
        return {"ok": False, "verdict": "التفريغ مفيهوش جمل كاملة"}
    picked = sorted(sentences, key=lambda s: (-len(s.split()), s))[: max(1, int(max_points))]
    return {"ok": True, "points": picked, "count": len(picked),
            "verdict": f"{len(picked)} نقاط أساسية من الرسالة الصوتية"}


def strip_symbols_for_speech(text: str) -> dict:
    """تجنب قراءة الرموز والروابط حرفيًا في الصيغ المسموعة (البند ١٣٢٢)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    removed = [s for s in SPEECH_SYMBOLS if s in body]
    links = re.findall(r"https?://\S+", body)
    out = to_spoken(body)["text"]
    return {"ok": True, "text": out, "removed": removed, "links": len(links),
            "verdict": (f"اتشال {len(removed)} رمز و{len(links)} رابط قبل القراءة الصوتية"
                        if removed or links else "مفيش رموز ولا روابط تتقرا")}


def mark_unclear(transcript: str, unclear_positions) -> dict:
    """توضيح الكلمات غير الواضحة في التفريغ بعلامة (البند ١٣٢٦)."""
    words = str(transcript or "").split()
    if not words:
        return {"ok": False, "verdict": "مفيش تفريغ"}
    positions = [int(p) for p in (unclear_positions or [])]
    bad = [p for p in positions if not 1 <= p <= len(words)]
    if bad:
        return {"ok": False, "verdict": f"مواضع غير صالحة: {bad}"}
    marked = list(words)
    for p in positions:
        marked[p - 1] = f"[غير واضح: {marked[p - 1]}؟]"
    return {"ok": True, "text": " ".join(marked), "marked": len(positions),
            "verdict": (f"{len(positions)} كلمة معلّمة كغير واضحة" if positions
                        else "كل الكلمات واضحة")}


def text_fallback(quality: str) -> dict:
    """بديل نصي سريع عند ضعف الشبكة (البند ١٣٣١)."""
    q = str(quality or "").strip()
    if q not in ("جيدة", "متوسطة", "ضعيفة"):
        return {"ok": False, "verdict": "جودة شبكة غير معروفة"}
    if q == "جيدة":
        return {"ok": True, "audio": True, "text": True,
                "verdict": "الشبكة جيدة — الصوت والنص متاحين"}
    return {"ok": True, "audio": False, "text": True,
            "verdict": f"الشبكة {q} — النص يتبعت فورًا والصوت يتأجل"}


def diacritics_check(text: str) -> dict:
    """توضيح أخطاء التشكيل الشائعة (البند ١٣٣٣)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    words = body.split()
    undiacritized = [w for w in words if not any(c in DIACRITICS for c in w) and len(w) > 2]
    if not undiacritized:
        return {"ok": True, "problems": [], "verdict": "كل الكلمات مضبوطة"}
    return {"ok": False, "problems": undiacritized[:5],
            "verdict": f"{len(undiacritized)} كلمة بلا ضبط — يتوضح نطقها صوتيًا"}


def highlight_correct(answer: str, correct: str) -> dict:
    """إبراز الإجابة الصحيحة بعد محاولة الطالب (البند ١٣٣٧)."""
    ans, right = str(answer or "").strip(), str(correct or "").strip()
    if not right:
        return {"ok": False, "verdict": "مفيش إجابة صحيحة محددة"}
    if _norm(ans) == _norm(right):
        return {"ok": True, "same": True, "text": f"**الإجابة الصحيحة: {right}**",
                "verdict": "إجابتك مطابقة للصحيحة"}
    return {"ok": True, "same": False,
            "text": f"إجابتك: {ans or 'فاضية'}\n**الإجابة الصحيحة: {right}**",
            "verdict": "الصحيحة باينة لوحدها بعد المحاولة"}


def three_point_summary(text: str) -> dict:
    """ملخص سريع من ٣ نقاط (البند ١٣٣٩)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    sentences = [s.strip() for s in re.split(r"[.؛\n]+", body) if s.strip()]
    picked = sentences[:3]
    while len(picked) < 3:
        picked.append("—")
    return {"ok": True, "points": picked[:3], "count": 3,
            "verdict": "٣ نقاط بس"}


def alternative_explanation(current_style: str, requested: str = "") -> dict:
    """طلب شرح بديل إذا لم يناسب الشرح الأول (البند ١٣٤١)."""
    styles = ("مثال عملي", "قاعدة مختصرة", "خطوات مرقمة", "مقارنة")
    current = str(current_style or "").strip()
    if not current:
        return {"ok": False, "verdict": "مفيش شرح حالي محدد"}
    target = str(requested or "").strip()
    if target and target in styles and _norm(target) != _norm(current):
        return {"ok": True, "style": target, "verdict": f"هشرح بطريقة: {target}"}
    options = [s for s in styles if _norm(s) != _norm(current)]
    return {"ok": True, "style": options[0], "options": options,
            "verdict": "الشرح البديل: " + "، ".join(options)}


def question_options_link(question: str, options) -> dict:
    """توضيح العلاقة بين السؤال والخيارات (البند ١٣٤٤)."""
    q = str(question or "").strip()
    rows = [str(o) for o in (options or []) if str(o).strip()]
    if not q or not rows:
        return {"ok": False, "verdict": "محتاج السؤال والخيارات"}
    lines = [f"السؤال: {q}", ""] + [f"{i + 1}) {o}" for i, o in enumerate(rows)]
    return {"ok": True, "text": "\n".join(lines), "count": len(rows),
            "verdict": f"السؤال والخيارات ({len(rows)}) في بلوك واحد"}


def photo_guidance(meta: dict) -> dict:
    """إرشاد سريع عند إرسال صورة غير واضحة من كتاب (البند ١٣٤٦)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات صورة"}
    problems = []
    if meta.get("tilted"):
        problems.append("الصورة مايلة")
    if meta.get("faded"):
        problems.append("الصورة باهتة")
    if meta.get("incomplete"):
        problems.append("الإطار ناقص")
    if problems:
        return {"ok": True, "ok_image": False, "problems": problems,
                "guide": "صوّر الصفحة على سطح مستوي، بإضاءة قوية، وخد الصفحة كاملة",
                "verdict": "إرشاد: " + "، ".join(problems)}
    return {"ok": True, "ok_image": True, "problems": [],
            "verdict": "الصورة واضحة — ينفع أشتغل عليها"}


def scan_friendly(text: str) -> dict:
    """تنظيم الردود لسهولة المسح السريع قبل الامتحان (البند ١٣٤٨)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    sentences = [s.strip() for s in re.split(r"[.؛\n]+", body) if s.strip()]
    lines = []
    for s in sentences:
        label = "الحكم" if s.startswith(("الحكم", "حكم")) else (
            "الدليل" if "دليل" in s else ("الشرط" if "شرط" in s else "تفصيل"))
        lines.append(f"{label}: {s}")
    return {"ok": True, "text": "\n".join(lines), "count": len(lines),
            "verdict": f"{len(lines)} سطر مسمّى للمسح السريع"}


def warn_before_exceptions(warning: str, exceptions) -> dict:
    """إبراز التحذير أو القيد المهم قبل الاستثناءات (البند ١٣٥١)."""
    warn = str(warning or "").strip()
    rows = [str(e) for e in (exceptions or []) if str(e).strip()]
    if not warn:
        return {"ok": False, "verdict": "مفيش تحذير أو قيد"}
    text = f"**تحذير: {warn}**"
    if rows:
        text += "\n" + "\n".join(f"- {e}" for e in rows)
    return {"ok": True, "text": text, "verdict": "التحذير قبل الاستثناءات"}


def clean_voice_transcript(transcript: str) -> dict:
    """تفريغ صوتي مرتب للأسئلة السريعة أو العامية (البند ١٣٥٢)."""
    body = str(transcript or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش تفريغ"}
    fillers = ("يعني", "امم", "أأ", "ايه", "بص", "خلاص")
    out = body
    removed = 0
    for f in fillers:
        pattern = r"(?:^|[\s،.:؛])" + re.escape(f) + r"(?![\u0621-\u064a])"
        out, n = re.subn(pattern, " ", out)
        removed += n
    out = re.sub(r"\s{2,}", " ", out).strip()
    return {"ok": True, "text": out, "removed": removed,
            "verdict": (f"اتشال {removed} كلمة حشو من التفريغ" if removed
                        else "التفريغ مرتب أصلاً")}


def readable_summary_of_audio(transcript: str, max_points: int = 4) -> dict:
    """ملخص مقروء واضح لأي محتوى صوتي (البند ١٣٥٤)."""
    out = summarize_voice(transcript, max_points)
    if not out["ok"]:
        return out
    return {"ok": True, "points": out["points"], "count": out["count"],
            "verdict": f"ملخص مقروء في {out['count']} نقاط"}


def trim_spoken_repetition(script: str) -> dict:
    """تجنب إطالة المقاطع المسموعة بتفاصيل مكررة (البند ١٣٥٩)."""
    body = str(script or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص مسموع"}
    sentences = [s.strip() for s in re.split(r"[.؛\n]+", body) if s.strip()]
    kept, seen = [], []
    for s in sentences:
        key = set(_norm(s).split())
        if any(len(key & k) / max(1, len(key | k)) >= 0.6 for k in seen):
            continue
        seen.append(key)
        kept.append(s)
    removed = len(sentences) - len(kept)
    return {"ok": True, "text": ". ".join(kept), "removed": removed,
            "verdict": (f"اتشال {removed} تفصيل مكرر من المسموع" if removed
                        else "مفيش تكرار في المسموع")}


def verify_numbers(script: str, facts) -> dict:
    """تدقيق الأرقام والأسماء في الصيغ المقروءة والمسموعة (البند ١٣٦٠)."""
    body = str(script or "")
    rows = [f for f in (facts or []) if str(f.get("value") or "").strip()]
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    if not rows:
        return {"ok": False, "verdict": "مفيش أرقام أو أسماء مرجعية للمقارنة"}
    wrong = [f for f in rows if _norm(str(f["value"])) not in _norm(body)]
    if wrong:
        return {"ok": False, "wrong": wrong,
                "verdict": "أرقام أو أسماء مش مطابقة: " +
                           "، ".join(f"{w.get('label', '')}: {w['value']}" for w in wrong)}
    return {"ok": True, "wrong": [], "verdict": f"{len(rows)} رقم/اسم مطابق للمرجع"}


def switch_mode(current_mode: str, state: str) -> dict:
    """التبديل السلس بين المقروء والمسموع حسب حالة الطالب (البند ١٣٦١)."""
    mode = str(current_mode or "").strip()
    if mode not in ("مقروء", "مسموع"):
        return {"ok": False, "verdict": "النمط الحالي لازم يكون مقروء أو مسموع"}
    target = MODE_STATES.get(str(state or "").strip())
    if not target:
        return {"ok": False, "verdict": f"حالة غير معروفة: {state or 'فاضية'}"}
    if target == mode:
        return {"ok": True, "mode": mode, "changed": False,
                "verdict": f"تفضل على {mode} — مناسب لحالة {state}"}
    return {"ok": True, "mode": target, "changed": True,
            "verdict": f"اتحوّل من {mode} لـ{target} بسبب حالة {state}"}
