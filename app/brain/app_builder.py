"""وحدة بناء التطبيقات التفاعلية"""
MAX_HTML_BYTES = 300 * 1024

class BuildRefused(Exception):
    """استثناء رفض البناء مع سبب بالعربي"""
    def __init__(self, reason_ar: str):
        self.reason_ar = reason_ar
        super().__init__(reason_ar)

_PHRASES = (
    "اعملي تطبيق", "اعمل لي تطبيق", "اعمللي تطبيق", "ابني لي تطبيق", "ابنيلي تطبيق", "ابني لي موقع", "اعملي موقع", "عايز تطبيق", "عاوز تطبيق", "اعملي حاسبة", "اعمل لي حاسبة"
)

_VERBS = (
    "اعملي", "اعمل", "اعمللي", "اعمل لي", "ابني", "ابنيلي", "ابني لي",
    "سوّي", "سوي", "صمم", "صممي", "برمج", "برمجي", "عايز", "عاوز"
)

_THINGS = (
    "تطبيق", "ابليكيشن", "أبليكيشن", "موقع", "صفحة", "لعبة", "حاسبة",
    "أداة", "أداة", "برنامج", "ساعة", "مؤقت", "عداد", "حاسبة"
)

# إزالة علامات الترقيم لتسهيل المطابقة
def _normalize(text: str) -> str:
    return text.lower().replace("؟", " ").replace("!", " ").replace(".", " ")

def _has_verb(text: str) -> bool:
    for verb in _VERBS:
        if verb in text:
            return True
    return False

def _has_thing(text: str) -> bool:
    for thing in _THINGS:
        if thing in text:
            return True
    return False

def _is_question_about(text: str) -> bool:
    # لا نطابق إذا كان السؤال عن شيء وليس طلب صنع
    question_markers = ("ايه", "إيه", "ازاي", "سعر", "أحسن", "أفضل")
    if any(marker in text for marker in question_markers):
        return True
    return False

def looks_like_build_request(text) -> bool:
    """فحص ما إذا كان النص طلب بناء تطبيق"""
    if not text:
        return False
    lower = _normalize(text)
    # احتفظ بالعبارات القديمة
    if any(phrase in lower for phrase in _PHRASES):
        return True
    # نطلب أن يكون هناك فعل صنع + شيء لصنعه، دون أن نطابق الأسئلة
    if _is_question_about(lower):
        return False
    if _has_verb(lower) and _has_thing(lower):
        return True
    return False

INSTRUCTION = ( "اكتب ملف HTML واحد مستقل بذاته، CSS و JS مضمنين، " "لا روابط خارجية، لا وسم link، لا import، لا fetch، " "متوافق مع الجوال، كود فقط، السطر الأول <!DOCTYPE html>، " "السطر الأخير </html>, " "اكتب أصغر تطبيق يعمل: أقل من 40 سطراً للـ JavaScript، " "كل زر مربوط بمعالج onclick يعمل، ولا عناصر غير مستخدمة" )

def messages_for(request) -> list:
    """بناء قائمة رسائل للنموذج"""
    from app.brain.client import ChatMessage
    return [
        ChatMessage(role="system", content=INSTRUCTION),
        ChatMessage(role="user", content=request)
    ]

def strip_fences(reply) -> str:
    """إزالة أسوار الكود من الرد"""
    if not reply:
        return ""
    lines = reply.strip().splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].startswith("```"):
        lines = lines[:-1]
    return one_doctype("\n".join(lines).strip())

def one_doctype(html) -> str:
    """يفضل <!DOCTYPE html> واحد في أول الملف لو الموديل كتبه مرتين."""
    if not html:
        return html
    lines = html.splitlines(keepends=True)
    # نمر على أول الأسطر غير الفارغة فقط، ونحذف أي سطر إعلان doctype زائد
    # بعد السطر الأول، طالما بقى السطر التالي غير فارغ وبدوctype.
    first_content = None
    for i, line in enumerate(lines):
        if line.strip():
            first_content = i
            break
    if first_content is None:
        return html
    if not lines[first_content].lstrip().lower().startswith("<!doctype html>"):
        return html
    keep = first_content + 1
    while keep < len(lines):
        if not lines[keep].strip():
            keep += 1
            continue
        if lines[keep].lstrip().lower().startswith("<!doctype html>"):
            keep += 1
            continue
        break
    if keep == first_content + 1:
        return html
    return "".join(lines[:first_content + 1] + lines[keep:])

def validate_self_contained(html) -> str:
    """التحقق من أن HTML مستقل بذاته"""
    if not html or not html.strip():
        raise BuildRefused("الملف ناقص: فارغ")
    lower = html.lower()
    if "<html" not in lower:
        raise BuildRefused("الملف ناقص: وسم html مفقود")
    if "</html>" not in lower:
        raise BuildRefused("الملف ناقص: إغلاق html مفقود")
    if "</body>" not in lower:
        raise BuildRefused("الملف ناقص: إغلاق body مفقود")
    if "<script" in lower and "</script>" not in lower:
        raise BuildRefused("الملف ناقص: إغلاق script مفقود")
    if len(html.encode("utf-8")) > MAX_HTML_BYTES:
        raise BuildRefused("الملف كبير جداً: يتجاوز الحد المسموح")
    forbidden = ("http://", "https://", "//cdn", "@import", "<link", "fetch(", "xmlhttprequest", "import(")
    for bad in forbidden:
        if bad in lower:
            raise BuildRefused(f"محتوى ممنوع: {bad}")
    return html

_SHELL_HEAD = (
    "<!DOCTYPE html>\n"
    "<html lang=\"ar\" dir=\"rtl\">\n"
    "<head>\n"
    "  <meta charset=\"utf-8\">\n"
    "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
    "  <title>تطبيق</title>\n"
    "</head>\n"
    "<body>\n"
)

def wrap_fragment(body) -> str:
    """إصلاح قطعة HTML ناقصة"""
    if not body:
        return _SHELL_HEAD + "</body></html>"
    lower = body.lower()
    if "<html" in lower:
        result = body
        if "</body>" not in lower:
            result += "</body>"
        if "</html>" not in lower:
            result += "</html>"
        return result
    return _SHELL_HEAD + body + "</body></html>"

REPAIR_NOTE = (
    "أعد كتابة أصغر نسخة عاملة فقط، وأغلق الصفحة بـ </body></html>"
)

async def build(complete, request) -> str:
    """بناء التطبيق مع إعادة المحاولة عند الحاجة"""
    from app.brain.client import ChatMessage
    messages = messages_for(request)
    reply = await complete(messages)
    html = strip_fences(reply)
    try:
        return validate_self_contained(html)
    except BuildRefused as e:
        if "ناقص" in e.reason_ar:
            messages.append(ChatMessage(role="user", content=REPAIR_NOTE))
            retry_reply = await complete(messages)
            retry_html = strip_fences(retry_reply)
            try:
                return validate_self_contained(retry_html)
            except BuildRefused as e2:
                if "ناقص" in e2.reason_ar:
                    return validate_self_contained(wrap_fragment(retry_html))
                raise
        raise