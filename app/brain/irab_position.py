"""محقق المحل الإعرابي (حصاد ChatGPT #2568).

المشكلة: الموديل بيخلط بين **علامة الإعراب الظاهرة** و**المحل الإعرابي**، فيقول
«مبتدأ منصوب» أو «فاعل مجرور»، أو يدّي علامة ظاهرة لكلمة مبنية.
الحل: جدول أدوار ← حالة إعراب متوقعة، وقواعد العلامات (أصلية/فرعية/مقدرة/مبنية)،
والحكم من الجدول مش من الكلام.
"""
from __future__ import annotations

RAF = "رفع"
NASB = "نصب"
JARR = "جر"
JAZM = "جزم"

# الدور ← الحالة المتوقعة (None = يتبع ما قبله)
ROLES: dict[str, str | None] = {
    "مبتدأ": RAF, "خبر": RAF, "فاعل": RAF, "نائب فاعل": RAF,
    "اسم كان": RAF, "خبر إن": RAF, "مبتدأ ثان": RAF, "خبر لا النافية للجنس": RAF,
    "مفعول به": NASB, "اسم إن": NASB, "خبر كان": NASB, "اسم لا النافية للجنس": NASB,
    "مفعول فيه": NASB, "ظرف": NASB, "حال": NASB, "تمييز": NASB, "مفعول مطلق": NASB,
    # «كاد» من أفعال المقاربة وبتعمل عمل «كان»: اسمها مرفوع وخبرها منصوب.
    # «كاد زيدٌ يقومُ». (١٧ ديسمبر ٢٠٢٦ — الجدول كان بيقول اسم كاد منصوب.)
    "خبر كاد": NASB, "اسم كاد": RAF,
    "مفعول لأجله": NASB,
    # المستثنى مش دايمًا منصوب: «ما قام إلا زيدٌ» بدل مرفوع، و«ما مررت إلا
    # بزيدٍ» بدل مجرور. فمالوش حالة واحدة. (١٧ ديسمبر ٢٠٢٦.)
    "مستثنى": None,
    "اسم مجرور": JARR, "مضاف إليه": JARR,
    # خبر «إنّ» مرفوع: «إنّ اللهَ غفورٌ». (١٧ ديسمبر ٢٠٢٦.)
    "خبر حرف ناسخ": RAF,
    "نعت": None, "صفة": None, "معطوف": None, "بدل": None, "توكيد": None,
    "فعل مضارع": None, "فعل ماض": None, "فعل أمر": None,
}

MARKERS = {
    RAF: {"الضمة", "الضمة الظاهرة", "الضمة المقدرة", "الواو", "الألف", "ثبوت النون"},
    # «حذف النون» علامة جزم ونصب في الأفعال الخمسة، مش علامة نصب لاسم.
    NASB: {"الفتحة", "الفتحة الظاهرة", "الفتحة المقدرة", "الألف", "الياء", "الكسرة"},
    JARR: {"الكسرة", "الكسرة الظاهرة", "الكسرة المقدرة", "الياء", "الفتحة"},
    JAZM: {"السكون", "حذف النون", "حذف حرف العلة"},
}

# كلمات مبنية: مالهاش علامة ظاهرة، وبتاخد محل إعرابي
BUILT = ("هو", "هي", "هم", "هن", "أنا", "نحن", "أنت", "أنتم", "هذا", "هذه", "هؤلاء",
         "الذي", "التي", "الذين", "اللاتي", "من", "ما", "ماذا", "كم", "أين", "متى",
         "الآن", "أمس", "حيث", "إذا", "أي")

ALIASES = {"مرفوع": RAF, "منصوب": NASB, "مجرور": JARR, "مجزوم": JAZM,
           "رفع": RAF, "نصب": NASB, "جر": JARR, "جزم": JAZM}


class IrabError(ValueError):
    """مدخلات ناقصة أو غير مفهومة."""


def expected_case(role: str) -> str | None:
    """الحالة المتوقعة لدور معروف، أو None لو الدور تابع/فعل."""
    name = str(role or "").strip()
    if not name:
        raise IrabError("محتاج الدور الإعرابي")
    if name in ROLES:
        return ROLES[name]
    for known, case in ROLES.items():
        if known in name:
            return case
    raise IrabError(f"الدور «{name}» مش في الجدول — محتاج يتسجل قبل الحكم")


def is_built(word: str) -> bool:
    body = str(word or "").strip().strip("«»\"'()[]،.:؛!؟")
    return body in BUILT


def check(role: str, case: str = "", marker: str = "", word: str = "") -> dict:
    """الحكم: الدور والعلامة متوافقين؟ والمحل الإعرابي إيه؟"""
    wanted = expected_case(role)
    given = ALIASES.get(str(case or "").strip(), str(case or "").strip())
    marker_text = str(marker or "").strip()
    built = is_built(word) if word else False

    if built and given:
        return {"ok": False, "expected": wanted, "given": given, "built": True,
                "text": (f"«{word}» مبني، فمالهاش علامة إعراب ظاهرة — تتقال "
                         f"«مبني في محل {wanted or '…'}» مش «{given}».")}
    if wanted is None:
        return {"ok": True, "expected": None, "given": given, "built": built,
                "text": f"«{role}» دور تابع/فعل — بياخد حكم ما قبله، مفيش حالة مستقلة."}
    if not given:
        return {"ok": True, "expected": wanted, "given": "", "built": built,
                "text": f"«{role}» لازم يكون {wanted}."}
    if given != wanted:
        return {"ok": False, "expected": wanted, "given": given, "built": built,
                "text": f"«{role}» لازم {wanted} مش {given}."}
    allowed = MARKERS.get(wanted, set())
    if marker_text and marker_text not in allowed:
        return {"ok": False, "expected": wanted, "given": given, "built": built,
                "marker": marker_text,
                "text": (f"الحالة صح ({wanted}) بس العلامة «{marker_text}» مش من علامات "
                         f"{wanted} — المتوقع: {' أو '.join(sorted(allowed))}.")}
    detail = f"علامتها {marker_text}." if marker_text else ""
    return {"ok": True, "expected": wanted, "given": given, "built": built,
            "marker": marker_text,
            "text": f"«{role}» {wanted} صح. {detail}".strip()}
