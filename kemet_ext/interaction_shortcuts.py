"""وضوح القراءة والاختصارات: ملخصات عالية الوضوح، ترتيب المعطيات والمطلوب، نسخة عالية
الوضوح للنص المستخرج من صورة، إجابات قصيرة للأسئلة المباشرة، عرض النتيجة، التنقل بأوامر
نصية، مساحة النقر، اختصارات البدء، اختصار الأوامر، اختيار بالرقم، تقليل التمرير، مراجعة
سريعة بأمر واحد، إغلاق الجلسة، الانتقال بين المواد، والخطوة التالية بعد كل رد.

بنود دفعة ١١ جيميناي (high): ١٢٧٨–١٣٠٨.
"""
from __future__ import annotations

import re

SHORTCUTS = {
    "م": "مراجعة سريعة",
    "س": "سؤال جديد",
    "ن": "النتيجة",
    "خ": "إغلاق الجلسة",
    "ت": "الخطوة التالية",
}

MAX_LINE_CHARS = 60


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def high_clarity_summary(text: str, max_points: int = 5) -> dict:
    """ملخص عالي الوضوح لسرعة الاستيعاب (البند ١٢٧٨)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    sentences = [s.strip() for s in re.split(r"[.؛\n]+", body) if s.strip()]
    picked = sorted(sentences, key=lambda s: (-len(s.split()), s))[: max(1, int(max_points))]
    points = [" ".join(s.split()[:10]) for s in picked]
    return {"ok": True, "points": points, "count": len(points),
            "verdict": f"{len(points)} نقطة قصيرة بدل فقرة كثيفة"}


def order_givens(stem: str) -> dict:
    """ترتيب المعطيات والمطلوب في المسائل النصية (البند ١٢٨٣)."""
    body = str(stem or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش مسألة"}
    m = re.search(r"(?:فما|احسب|أوجد|أعرب|ما حكم|اوجد|احسب)", body)
    if not m:
        return {"ok": False, "verdict": "مفيش مطلوب واضح في المسألة"}
    givens = body[:m.start()].strip(" ،.:")
    wanted = body[m.start():].strip()
    if not givens:
        return {"ok": False, "verdict": "مفيش معطيات قبل المطلوب"}
    return {"ok": True, "givens": givens, "wanted": wanted,
            "text": f"المعطيات: {givens}\nالمطلوب: {wanted}",
            "verdict": "المعطيات والمطلوب اتفصلوا في سطرين"}


def ocr_clarity(text: str) -> dict:
    """نسخة عالية الوضوح للنص المستخرج من صورة (البند ١٢٨٤)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص مستخرج"}
    broken = len(re.findall(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s.,،؛:!?()\-]", body))
    ratio = round(broken / max(1, len(body)), 3)
    if ratio > 0.05:
        return {"ok": False, "broken_ratio": ratio,
                "ask": "صوّر الصفحة تاني بإضاءة أحسن وبالإطار كامل",
                "verdict": "النص المستخرج فيه حروف مشوهة — ما ينفعش نعتمد عليه"}
    return {"ok": True, "broken_ratio": ratio, "text": body.strip(),
            "verdict": "النص المستخرج واضح"}


def short_direct_answer(kind: str, answer: str) -> dict:
    """إجابة قصيرة مركزة للأسئلة المباشرة (البند ١٢٨٧)."""
    body = str(answer or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش إجابة"}
    if str(kind) != "مباشر":
        return {"ok": True, "text": body, "trimmed": False,
                "verdict": "سؤال مش مباشر — الإجابة كاملة مطلوبة"}
    words = body.split()
    short = " ".join(words[:15])
    return {"ok": True, "text": short + (" …" if len(words) > 15 else ""),
            "trimmed": len(words) > 15,
            "verdict": "إجابة مباشرة قصيرة"}


def result_line(text: str, result: str) -> dict:
    """عرض النتيجة بخط واضح في نهاية العملية (البند ١٢٩٠)."""
    body = str(text or "").strip()
    res = str(result or "").strip()
    if not body or not res:
        return {"ok": False, "verdict": "محتاج النص والنتيجة"}
    if _norm(res) in _norm(body):
        body = re.sub(re.escape(res), "", body).strip()
    return {"ok": True, "text": f"{body}\n\nالنتيجة: {res}".strip(),
            "verdict": "النتيجة في سطر واضح آخر الرد"}


def quick_nav(sections) -> dict:
    """التنقل السريع بين أجزاء الرد بأوامر نصية قصيرة (البند ١٢٩٢)."""
    rows = [str(s) for s in (sections or []) if str(s).strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش أجزاء"}
    commands = [{"command": str(i + 1), "section": s} for i, s in enumerate(rows)]
    return {"ok": True, "commands": commands,
            "hint": "اكتب رقم الجزء للانتقال له",
            "verdict": f"{len(rows)} جزء بأرقام — تنقل من غير تمرير"}


def button_spacing(buttons) -> dict:
    """تكبير مساحة النقر في أزرار البوت (البند ١٢٩٣)."""
    rows = [b for b in (buttons or []) if str(b.get("label") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش أزرار"}
    crowded = [r for r in rows if int(r.get("per_row", 1)) > 2]
    small = [r for r in rows if int(r.get("height_px", 44)) < 44]
    if crowded or small:
        return {"ok": False, "crowded": len(crowded), "small": len(small),
                "fix": "زرّين في الصف بحد أدنى ٤٤ بكسل للارتفاع",
                "verdict": "أزرار متزاحمة أو صغيرة — تتصمم من جديد"}
    return {"ok": True, "verdict": "الأزرار كبيرة ومتباعدة"}


def start_shortcuts(profile: dict) -> dict:
    """اختصارات فورية لبدء المذاكرة بدون إعداد طويل (البند ١٢٩٥)."""
    if not profile:
        return {"ok": False, "verdict": "مفيش ملف طالب"}
    subject = str(profile.get("last_subject") or profile.get("subject") or "").strip()
    if not subject:
        return {"ok": True, "shortcuts": [{"command": "م", "action": "مراجعة سريعة"}],
                "verdict": "مفيش مادة محفوظة — اختصار واحد للبدء"}
    return {"ok": True,
            "shortcuts": [{"command": "م", "action": f"مراجعة سريعة في {subject}"},
                          {"command": "س", "action": "سؤال جديد"}],
            "verdict": f"اختصارين للبدء في {subject} من غير إعداد"}


def resolve_shortcut(command: str) -> dict:
    """اختصار الأوامر الشائعة لحروف سهلة (البند ١٢٩٧)."""
    key = str(command or "").strip()
    action = SHORTCUTS.get(key)
    if not action:
        return {"ok": False, "verdict": f"«{key}» مش اختصار معروف"}
    return {"ok": True, "command": key, "action": action,
            "verdict": f"«{key}» = {action}"}


def pick_by_number(items, choice) -> dict:
    """اختيار رقم السؤال أو الخيار بكتابة رقم مباشر (البند ١٢٩٩)."""
    rows = list(items or [])
    if not rows:
        return {"ok": False, "verdict": "مفيش عناصر للاختيار"}
    try:
        idx = int(str(choice).strip())
    except (TypeError, ValueError):
        return {"ok": False, "verdict": "الاختيار لازم يكون رقم"}
    if not 1 <= idx <= len(rows):
        return {"ok": False, "verdict": f"الرقم لازم يكون بين ١ و{len(rows)}"}
    return {"ok": True, "picked": rows[idx - 1], "index": idx,
            "verdict": f"اتختار العنصر {idx}"}


def wrap_lines(text: str, max_chars: int = MAX_LINE_CHARS) -> dict:
    """تنظيم الردود لتقليل التمرير الأفقي (البند ١٣٠١)."""
    body = str(text or "").strip()
    if not body:
        return {"ok": False, "verdict": "مفيش نص"}
    max_chars = max(20, int(max_chars))
    lines = []
    for paragraph in body.splitlines() or [body]:
        words, current = paragraph.split(), ""
        for w in words:
            if len(current) + len(w) + 1 > max_chars:
                lines.append(current)
                current = w
            else:
                current = (current + " " + w).strip()
        if current:
            lines.append(current)
    longest = max((len(l) for l in lines), default=0)
    return {"ok": True, "text": "\n".join(lines), "lines": len(lines), "longest": longest,
            "verdict": f"{len(lines)} سطر، أطولهم {longest} حرف — مفيش تمرير أفقي"}


def quick_review_command(subject: str = "", count: int = 5) -> dict:
    """بدء مراجعة سريعة بأمر واحد (البند ١٣٠٢)."""
    count = int(count)
    if count <= 0:
        return {"ok": False, "verdict": "عدد الأسئلة لازم يكون أكبر من صفر"}
    target = str(subject or "").strip() or "آخر مادة"
    return {"ok": True, "command": "م", "subject": target, "count": count,
            "verdict": f"«م» = مراجعة {count} أسئلة في {target} فورًا"}


def close_session(confirm: bool = False) -> dict:
    """إغلاق سريع ونظيف للجلسة (البند ١٣٠٤)."""
    if not confirm:
        return {"ok": True, "closed": False, "prompt": "اكتب «خ» أو أكّد الإغلاق",
                "verdict": "محتاج تأكيد قبل إغلاق الجلسة"}
    return {"ok": True, "closed": True,
            "steps": ("حفظ التقدم", "إغلاق الجلسة", "تسجيل الخروج لو جهاز مشترك"),
            "verdict": "الجلسة اتقفلت والتقدم اتحفظ"}


def switch_subject(current: str, target: str) -> dict:
    """الانتقال بين المواد بسهولة عبر النص (البند ١٣٠٥)."""
    current, target = str(current or "").strip(), str(target or "").strip()
    if not target:
        return {"ok": False, "verdict": "محتاج المادة اللي عايز تروحلها"}
    if current and _norm(current) == _norm(target):
        return {"ok": True, "changed": False, "verdict": f"إنت أصلاً في {target}"}
    return {"ok": True, "changed": True, "from": current or "بدون مادة", "to": target,
            "verdict": f"الانتقال من {current or 'بدون مادة'} لـ{target} في خطوة واحدة"}


def next_step(step: str = "") -> dict:
    """إبراز الخطوة التالية الواضحة بعد كل رد (البند ١٣٠٨)."""
    text = str(step or "").strip()
    if not text:
        return {"ok": False, "verdict": "مفيش خطوة تالية محددة — ما نعرضش اختيار وهمي"}
    return {"ok": True, "text": f"الخطوة التالية: {text}",
            "verdict": f"الخطوة التالية واضحة: {text}"}
