# رد إنجليزي على سؤال عربي بيتصلّح مرة واحدة، ولو فشل بنقولها بالعربي بصراحة.
# الفكرة إن أي رد فيه حروف لاتينية بس (من غير عربي) يعدّل، مش نسيب يطلع كلمة إنجليزي واحدة.
# تاريخ: ١٩ ديسمبر ٢٠٢٦

ARABIC_FALLBACK = "معرفتش أكتب الإجابة دي بالعربي — جرّب تسألني بصيغة تانية."
REPAIR_INSTRUCTION = "اكتب إجابتك بالعربي بالكامل. ممنوع كلمة إنجليزي لوحدها."


def has_arabic(text: str) -> bool:
    # أي حرف في البلوك العربي U+0600-U+06FF
    return any('\u0600' <= ch <= '\u06ff' for ch in str(text or ""))


def has_latin(text: str) -> bool:
    # أي حرف إنجليزي ASCII
    return any(('a' <= ch <= 'z') or ('A' <= ch <= 'Z') for ch in str(text or ""))


def needs_arabic(question: str) -> bool:
    # السؤال فيه حروف عربية يعني عايز رد عربي
    return has_arabic(question)


def is_latin_only(reply: str) -> bool:
    # فيه لاتينية وصفر عربي = رد إنجليزي خالص (مش مخلوط)
    return has_latin(reply) and not has_arabic(reply)


def should_repair(question: str, reply: str) -> bool:
    # سؤال عربي + رد لاتيني بس = لازم نصلّح
    return needs_arabic(question) and is_latin_only(reply)
