"""استخراج نص الكراسة المصوّرة: مسار الاستلام كمحتوى شخصي، معاينة قبل اعتماد النص، حدود
الصفحة المكتوبة، تصحيح الميل، كشف الصفحة المقلوبة، تقييم قابلية القراءة، تحسين التباين
المحلي، حفظ الأصل، المناطق المتعددة، الحواشي، التعداد اليدوي، الخط الشخصي، سجل تصحيحات
OCR، حماية التشكيل، الأرقام الهندية، والكسور المكتوبة يدويًا.

بنود دفعة ١٢ chatgpt (high): ١٤٩٦–١٥٣١.
"""
from __future__ import annotations

import re

ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
INDIAN_DIGITS = "٠١٢٣٤٥٦٧٨٩"
LATIN_DIGITS = "0123456789"

MAX_SKEW = 12.0
MIN_READABILITY = 0.5


def _norm(text: str) -> str:
    t = str(text or "")
    t = re.sub(r"[\u064b-\u0652\u0670\u0640]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي")
    t = re.sub(r"[^\u0621-\u064a\u0660-\u06690-9a-zA-Z\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def paper_intake(message: dict) -> dict:
    """مسار استلام صورة الكراسة كمحتوى شخصي (البند ١٤٩٦)."""
    if not message:
        return {"ok": False, "verdict": "مفيش رسالة"}
    if message.get("kind") != "image":
        return {"ok": False, "verdict": "الرسالة مش صورة — ما تدخلش مسار الكراسة"}
    if not message.get("paper_detected", False):
        return {"ok": False, "verdict": "الصورة مش باين فيها كراسة — مسار عادي"}
    return {"ok": True, "route": "محتوى شخصي", "owner": message.get("owner"),
            "start_ocr": True,
            "verdict": "صورة الكراسة دخلت مسار المحتوى الشخصي وبدأت المعالجة"}


def ocr_preview(pages, confirmed: bool = False) -> dict:
    """معاينة الصفحة قبل اعتماد نص OCR (البند ١٤٩٧)."""
    rows = [p for p in (pages or []) if p.get("text") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش صفحات مقروءة"}
    preview = [{"page": p.get("page", i + 1), "sample": str(p["text"])[:80]}
               for i, p in enumerate(rows)]
    if not confirmed:
        return {"ok": True, "adopted": False, "preview": preview,
                "ask": "راجع المعاينة: النص مطابق للي مكتوب؟",
                "verdict": "النص مش هيتعتمد قبل ما تشوف المعاينة"}
    return {"ok": True, "adopted": True, "pages": len(preview),
            "verdict": f"اتعتمد نص {len(preview)} صفحة بعد المعاينة"}


def page_bounds(meta: dict) -> dict:
    """كشف حدود الصفحة المكتوبة (البند ١٤٩٨)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات صورة"}
    ratio = float(meta.get("content_ratio", 1.0))
    extras = [str(x) for x in (meta.get("extras") or []) if str(x).strip()]
    if ratio < 0.4:
        return {"ok": False, "need_crop": True, "content_ratio": ratio,
                "advice": "اقرب الكاميرا للصفحة أو اقص الصورة",
                "verdict": "النص واخد أقل من ٤٠٪ من الصورة — في حاجات برّه الصفحة"}
    if extras:
        return {"ok": False, "need_crop": True, "extras": extras,
                "verdict": "في عناصر برّه الصفحة: " + "، ".join(extras)}
    return {"ok": True, "need_crop": False, "verdict": "حدود الصفحة سليمة"}


def deskew(angle: float) -> dict:
    """تصحيح ميل سطور الكراسة (البند ١٤٩٩)."""
    value = float(angle)
    if abs(value) <= 0.5:
        return {"ok": True, "rotate": 0.0, "verdict": "الصفحة مستقيمة"}
    if abs(value) > MAX_SKEW:
        return {"ok": False, "rotate": None, "angle": value,
                "advice": "صوّر الصفحة تاني على سطح مستوي",
                "verdict": f"الميل {value:g} درجة أكبر من المسموح — التصحيح هيشوّه النص"}
    return {"ok": True, "rotate": -value,
            "verdict": f"يتلف الصورة {abs(value):g} درجة لتصحيح الميل"}


def detect_rotation(meta: dict) -> dict:
    """كشف الصفحة المقلوبة (البند ١٥٠١)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات صورة"}
    orientation = int(meta.get("orientation", 0))
    if orientation % 360 == 0:
        return {"ok": True, "upside_down": False, "verdict": "الصفحة في وضعها"}
    if orientation % 180 == 0:
        return {"ok": True, "upside_down": True, "rotate": 180,
                "verdict": "الصفحة مقلوبة ١٨٠ درجة — تتدوّر قبل OCR"}
    return {"ok": True, "upside_down": True, "rotate": (360 - orientation) % 360,
            "verdict": f"الصفحة مايلة {orientation} درجة — تتدوّر قبل OCR"}


def readability_score(meta: dict) -> dict:
    """تقييم قابلية قراءة الكراسة قبل المعالجة (البند ١٥٠٢)."""
    if not meta:
        return {"ok": False, "verdict": "مفيش بيانات صورة"}
    score = float(meta.get("readability", 0))
    if score < MIN_READABILITY:
        return {"ok": False, "process": False, "score": score,
                "ask": "صوّر تاني بإضاءة أحسن وبتركيز أوضح",
                "verdict": f"قابلية القراءة {score:.0%} — مش هضيع وقت في معالجة مش هتنجح"}
    return {"ok": True, "process": True, "score": score,
            "verdict": f"قابلية القراءة {score:.0%} — المعالجة مضمونة"}


def local_contrast(regions) -> dict:
    """تحسين التباين المحلي لأجزاء الصفحة (البند ١٥٠٣)."""
    rows = [r for r in (regions or []) if r.get("contrast") is not None]
    if not rows:
        return {"ok": False, "verdict": "مفيش مناطق مقاسة"}
    weak = [r for r in rows if float(r["contrast"]) < 0.35]
    if weak:
        return {"ok": False, "weak": len(weak), "total": len(rows),
                "fix": "تحسين تباين محلي للمناطق الضعيفة بس",
                "verdict": f"{len(weak)} منطقة إضاءتها ضعيفة — تتحسن محليًا"}
    return {"ok": True, "verdict": "التباين كافي في كل المناطق"}


def keep_original(image: dict) -> dict:
    """حفظ النسخة الأصلية دون تعديل (البند ١٥٠٩)."""
    if not image:
        return {"ok": False, "verdict": "مفيش صورة"}
    if not image.get("original_path"):
        return {"ok": False, "verdict": "الصورة مش محفوظة كأصل — التحسين هيمسحها"}
    return {"ok": True, "original": image["original_path"],
            "derived": image.get("derived_path", ""),
            "verdict": "الأصل محفوظ والمعالجة على نسخة مشتقة"}


def multi_region(page: dict) -> dict:
    """معالجة الصفحة متعددة المناطق (البند ١٥١٠)."""
    if not page:
        return {"ok": False, "verdict": "مفيش صفحة"}
    regions = {k: str(page.get(k) or "").strip() for k in ("main", "side", "footer")}
    present = {k: v for k, v in regions.items() if v}
    if not present.get("main"):
        return {"ok": False, "verdict": "مفيش متن رئيسي في الصفحة"}
    return {"ok": True, "regions": list(present),
            "verdict": "المناطق: " + "، ".join(present)}


def extract_margins(notes) -> dict:
    """استخراج الحواشي المكتوبة (البند ١٥١٢)."""
    rows = [str(n).strip() for n in (notes or []) if str(n).strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش حواشي مقروءة"}
    return {"ok": True, "notes": rows, "count": len(rows),
            "verdict": f"{len(rows)} حاشية اتقرأت"}


def manual_numbering(text: str) -> dict:
    """التعرف على التعداد اليدوي (البند ١٥١٧)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    found = re.findall(r"(?:^|\s)([١-٩]|[1-9]|[أ-ي])[\)\-\.]", body)
    if not found:
        return {"ok": True, "items": [], "verdict": "مفيش تعداد يدوي باين"}
    return {"ok": True, "items": found, "count": len(found),
            "verdict": f"{len(found)} عنصر تعداد — يتحول لقائمة مرقمة"}


def personal_handwriting(samples) -> dict:
    """قاموس الخط الشخصي للطالب (البند ١٥٢١)."""
    rows = [s for s in (samples or []) if str(s.get("letter") or "").strip()]
    if not rows:
        return {"ok": False, "verdict": "مفيش عينات خط"}
    mapping = {}
    for s in rows:
        letter = str(s["letter"])
        mapping.setdefault(letter, []).append(str(s.get("shape", "")))
    ambiguous = [k for k, v in mapping.items() if len(set(v)) > 1]
    return {"ok": True, "letters": len(mapping), "ambiguous": ambiguous,
            "verdict": (f"{len(mapping)} حرف متسجل، و{len(ambiguous)} حرف ليه أكتر من شكل"
                        if ambiguous else f"{len(mapping)} حرف بأشكال ثابتة")}


def ocr_corrections_log(history) -> dict:
    """سجل تصحيحات OCR الشخصية (البند ١٥٢٢)."""
    counts = {}
    for h in history or []:
        key = str(h.get("wrong") or "").strip()
        right = str(h.get("right") or "").strip()
        if key and right:
            counts[(key, right)] = counts.get((key, right), 0) + 1
    if not counts:
        return {"ok": False, "verdict": "مفيش تصحيحات مسجلة"}
    repeated = [{"wrong": k[0], "right": k[1], "times": v} for k, v in counts.items() if v > 1]
    return {"ok": True, "pairs": len(counts), "repeated": repeated,
            "verdict": (f"{len(repeated)} خطأ OCR متكرر — يتصلح تلقائيًا بعد كده"
                        if repeated else "كل التصحيحات مرة واحدة — مفيش نمط متكرر")}


def preserve_diacritics(original: str, normalized: str) -> dict:
    """حماية التشكيل الأصلي المكتوب (البند ١٥٢٤)."""
    marks = ("َ", "ُ", "ِ", "ً", "ٌ", "ٍ", "ْ", "ّ")
    original_marks = sum(1 for c in str(original or "") if c in marks)
    normalized_marks = sum(1 for c in str(normalized or "") if c in marks)
    if original_marks and not normalized_marks:
        return {"ok": False, "lost": original_marks,
                "verdict": f"التطبيع شال {original_marks} علامة تشكيل كتبها الطالب — مرفوض"}
    if normalized_marks < original_marks:
        return {"ok": False, "lost": original_marks - normalized_marks,
                "verdict": f"ناقص {original_marks - normalized_marks} علامة تشكيل"}
    return {"ok": True, "verdict": "التشكيل المكتوب محفوظ"}


def arabic_indic_numbers(text: str) -> dict:
    """كشف الأرقام الهندية وخلطها باللاتينية (البند ١٥٣٠)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    indian = [c for c in body if c in INDIAN_DIGITS]
    latin = [c for c in body if c in LATIN_DIGITS]
    if indian and latin:
        return {"ok": False, "indian": len(indian), "latin": len(latin),
                "advice": "وحّد شكل الأرقام في النص",
                "verdict": "النص فيه أرقام هندية ولاتينية مع بعض"}
    return {"ok": True, "indian": len(indian), "latin": len(latin),
            "verdict": "الأرقام بشكل واحد"}


def protect_fractions(text: str) -> dict:
    """حماية الكسور المكتوبة يدويًا (البند ١٥٣١)."""
    body = str(text or "")
    if not body.strip():
        return {"ok": False, "verdict": "مفيش نص"}
    fractions = re.findall(r"(\d+)\s*/\s*(\d+)", body)
    if not fractions:
        return {"ok": True, "fractions": [], "verdict": "مفيش كسور في النص"}
    fixed = body
    for a, b in fractions:
        fixed = fixed.replace(f"{a}/{b}", f"{a}⁄{b}")
    return {"ok": True, "fractions": [f"{a}/{b}" for a, b in fractions],
            "text": fixed,
            "verdict": f"{len(fractions)} كسر محمي بعلامة كسر حقيقية"}
