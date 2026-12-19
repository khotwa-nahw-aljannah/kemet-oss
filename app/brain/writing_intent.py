"""طلبات الكتابة: «اكتبلي رسالة اعتذار لمدرسي».

١٨ ديسمبر ٢٠٢٦ — قرار أحمد: كيميت مساعد عام مش بوت مذاكرة. قياس حي على
`a63bf6a`: طلب الكتابة ده رجع «مفيش مصدر موثوق للسؤال ده عندي دلوقتي».
رسالة اعتذار مش ادعاء عن العالم، فمالهاش لازمة مصدر — اللي يهم إنها تتكتب
كويس وماتخترعش وقائع (اسم مدرس، تاريخ، رقم).
"""
from __future__ import annotations

import re

ASK = re.compile(
    r"(?:اكتب|اكتبلي|اكتب لي|اكتبى|صيغ|صيغلي|صيغ لي|حرر|حررلي|جهزلي|جهز لي|"
    r"اعمل|اعملي|عمل لي)\s*\S{0,12}"
    r"|(?:عايز|عاوز|محتاج)\s+\S{0,10}(?:رساله|رسالة|ايميل|إيميل|بوست|منشور|خطاب)",
)
THING = re.compile(
    r"(رساله|رسالة|ايميل|إيميل|بوست|منشور|خطاب|اعتذار|تعزيه|تعزية|تهنئه|تهنئة|"
    r"شكوى|شكر|سيره ذاتيه|سيرة ذاتية|سي في|cv|كفر لتر|cover letter|"
    r"كابشن|caption|تعليق|كومنت|منشور|موضوع تعبير|تعبير|مقال|براجراف|paragraph)",
    re.IGNORECASE,
)

INSTRUCTION = (
    "ده طلب كتابة، مش سؤال عن حقيقة: اكتب النص المطلوب كمسودة جاهزة، بلغة "
    "عربية سليمة وبالنبرة المناسبة للموقف، وابدأ بالنص نفسه من غير مقدمة "
    "عن نفسك. ممنوع تخترع وقائع: مفيش أسماء ناس ولا تواريخ ولا أرقام ولا "
    "جهات مش موجودة في الطلب — سيب مكانها أقواس مربعة زي [اسم المدرس] "
    "عشان المستخدم يكمّلها. وماتقولش إن النص ده من كتب أو من مصدر."
)


def is_writing_request(text: str) -> bool:
    """طلب كتابة نص (رسالة/إيميل/بوست/تعبير) مش سؤال معرفة."""
    body = str(text or "").strip()
    if not body or len(body) < 6:
        return False
    if not THING.search(body):
        return False
    return bool(ASK.search(body))


def instruction() -> str:
    return INSTRUCTION


_PERSONAL = re.compile(
    r"رس[اإ]ل[هة]|[إا]يميل|خطاب|اعتذار|تعزي[هة]|تهنئ[هة]|شكوى|سير[هة]\s+ذاتي[هة]|\b(?:cv|cover letter)\b",
    re.IGNORECASE,
)
_DRAFT_FIELDS = {
    "company": ("الشركة", "اسم الشركة"),
    "recipient": ("اسم المستلم", "اسم المدرس", "المستلم"),
    "sender": ("اسمي", "اسم المرسل", "اسم الطالب"),
    "role": ("الوظيفة", "اسم الوظيفة"),
    "subject": ("الموضوع",),
    "details": ("التفاصيل", "نص الرسالة", "النص"),
    "skills": ("المهارات", "الخبرة"),
}


def _stated_fields(request: str) -> dict[str, str]:
    labels = {label: field for field, variants in _DRAFT_FIELDS.items() for label in variants}
    choices = "|".join(sorted(map(re.escape, labels), key=len, reverse=True))
    pattern = re.compile(r"(?:^|[\s؛،])(" + choices + r")\s*[:：]\s*([^\n؛;،]+)")
    return {labels[m.group(1)]: m.group(2).strip() for m in pattern.finditer(request)
            if 0 < len(m.group(2).strip()) <= 240}


def grounded_correspondence(text: str) -> str | None:
    """Build messages people may send without any model-generated facts.

    Factual fields are exact spans from the question or placeholders. Connective
    phrasing is fixed. Creative posts and essays still use the writing model.
    """
    request = str(text or "").strip()
    if not is_writing_request(request) or not _PERSONAL.search(request):
        return None
    fields = _stated_fields(request)
    teacher = bool(re.search(r"(?:مدرس[ىي]|[أا]ستاذ[ىي]|للمدرس|للمعلم)", request))
    receiver = fields.get("recipient", "[اسم المدرس]" if teacher else "[اسم المستلم]")
    sender = fields.get("sender", "[اسم الطالب]" if teacher else "[اسم المرسل]")
    greeting = (f"أستاذي {receiver}،" if teacher and "recipient" not in fields
                else f"مرحبًا {receiver}،")
    if "اعتذار" in request or "أعتذر" in request:
        late = bool(re.search(r"(?:ات[أا]خرت|ت[أا]خرت|ت[أا]خري|الت[أا]خير)", request))
        incident = "تأخري" if late else fields.get("subject", "[الموقف اللي بتعتذر عنه]")
        reason = re.search(r"\bبسبب\s+([^\n؛،.!؟]+)", request)
        reason_text = reason.group(1).strip() if reason and len(reason.group(1)) <= 100 else ""
        cause = f" بسبب {reason_text}" if reason_text else ""
        details = f"\n{fields['details']}" if fields.get("details") else ""
        return f"{greeting}\n\nأعتذر عن {incident}{cause}.{details}\nشكرًا لتفهمك.\n\n{sender}"
    summer = bool(re.search(r"(?:شغل|عمل|وظيف[هة])\s+(?:ال)?صيف(?:ي)?\b", request))
    application = summer or bool(re.search(r"(?:[أا]قدم|تقد[يم]م?|ترشح).{0,45}(?:شغل|وظيف[هة]|عمل)", request))
    if application:
        company = fields.get("company", "[اسم الشركة]")
        role = fields.get("role", "العمل الصيفي" if summer else "[اسم الوظيفة]")
        details = fields.get("skills") or fields.get("details") or "[خبرة أو مهارة حابب تذكرها]"
        return (f"الموضوع: التقدم لفرصة {role}\n\nالسادة فريق {company}،\n\n"
                f"أود التقدم لفرصة {role} لديكم.\n{details}\n\n"
                f"شكرًا لوقتكم.\n\n{sender}\n[وسيلة التواصل]")
    if re.search(r"سير[هة]\s+ذاتي[هة]|\bcv\b", request, re.IGNORECASE):
        return (f"{fields.get('sender', '[الاسم]')}\n[وسيلة التواصل]\n\n"
                f"المهارات والخبرة\n{fields.get('skills', '[المهارات والخبرات ذات الصلة]')}\n\n"
                "التعليم\n[المؤهل والجهة]")
    subject = fields.get("subject", "[موضوع الرسالة]")
    details = fields.get("details", "[النقطة اللي عايز تقولها أو تطلبها]")
    return f"الموضوع: {subject}\n\n{greeting}\n\n{details}\n\nمع التحية،\n{sender}"
