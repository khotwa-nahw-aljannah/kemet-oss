"""كشف السؤال الناقص قبل ما يتبعت للموديل.

سؤال زي «اشرحلي» أو «حل المسألة» من غير موضوع أو أرقام: الموديل هيخترع
تفاصيل عشان يجاوب. الأفضل نسأل سؤال توضيحي واحد قصير بدل اختراع.
الكشف ده نصّي (بلا موديل) فبيتقاس بتستات ثابتة.
"""
from __future__ import annotations

import re

# أفعال/أوامر محتاجة موضوع بعدها.
_COMMANDS = ("اشرح", "اشرحلي", "فسر", "فسرلي", "وضح", "وضحلي", "علل", "قارن",
             "لخص", "لخصلي", "ترجم", "حل", "حللي", "اذكر", "اكتب", "أعرب", "اعرب")
# كلمات مفيش فيها موضوع (ضمائر/حشو) لوحدها.
_FILLER = {"لي", "لنا", "من", "فضلك", "بليز", "بس", "كده", "ده", "دي", "لو",
           "سمحت", "أرجوك", "ارجوك", "quickly", "please", "the", "a"}
_QUESTION_HEADS = ("ما معني", "ما معنى", "ما اعراب", "ما إعراب", "ما الفرق بين",
                   "ما هو", "ما هي", "عرف", "عرّف")


# «كام 4-26؟» ممكن تكون ٢٦ ابريل أو ٤ ناقص ٢٦. لو الرقمين يصلحوا يوم/شهر
# ومفيش «=» ولا فعل حساب ولا نيّة بتاكل التاريخ (باقي كام يوم، مواعيدي)،
# نسأل بدل ما نخمّن. التخمين هنا بيبعت جواب مش بتاع السؤال.
_DATE_PAIR = re.compile(r"(?<![\d/])(\d{1,2})\s*[/\-]\s*(\d{1,2})(?![\d/])")
_DATE_INTENTS = ("باقي كام يوم", "فاضل كام يوم", "كام يوم على", "كام يوم فاضل",
                 "مواعيدي", "مواعيد", "تقويم", "الوارد", "الإيميلات", "ايميلاتي")
_CALC_VERBS = ("احسب", "احسبلي", "ناتج", "يساوي", "يساوى")


def date_or_sum_question(text: str) -> str | None:
    """سؤال ممكن يكون تاريخ وممكن يكون طرح: بيرجّع سؤال توضيحي أو None."""
    body = " ".join(str(text or "").split())
    if "=" in body:
        return None
    if any(verb in body for verb in _CALC_VERBS):
        return None
    if any(intent in body for intent in _DATE_INTENTS):
        return None
    if not any(mark in body for mark in ("كام", "؟", "?")):
        return None
    for first, second in _DATE_PAIR.findall(body):
        day, month = int(first), int(second)
        if 1 <= day <= 31 and 1 <= month <= 31:
            return (f"تقصد تاريخ {day}/{month} ولا {day} ناقص {month}؟ "
                    f"اكتبها صريحة وأنا أحسبها.")
    return None


# أوامر الحل بالكلمة نفسها: «حل» و«حللي» أوامر، و«حلو» و«حلوان» مش أوامر.
SOLVE_COMMANDS = {"حل", "حللي", "حلها", "احل", "احللي", "احللها"}


def _words(text: str) -> list[str]:
    cleaned = re.sub(r"[^\w\s]", " ", str(text or ""))
    return [word for word in cleaned.split() if word]



# سؤال بيشاور على ملف/صورة ومفيش حاجة مرفقة: الرد لازم يقول كده، مش يجاوب
# من كتاب. (١٦ ديسمبر ٢٠٢٦ — تقرير المقارنة: ردّ عن مجال مغناطيسي واستشهد
# بصفحة ٧٧ لسؤال بيقول «الأسئلة اللي في الملف ده» ومفيش ملف.)
_FILE_REFERENCE = re.compile(
    r"(?:"
    r"(?:ال)?ملف(?:\s+(?:ده|دي|هذا|هذه|اللي|المرفق|اللى))|"
    r"(?:ال)?مرفق(?:ات)?|"
    r"(?:ال)?صفح(?:ة|ات)\s+(?:اللي|اللى)\s+في\s+(?:ال)?ملف|"
    r"(?:ال)?أسئل(?:ة|ه)\s+(?:اللي|اللى)\s+في|"
    r"(?:ال)?صور(?:ة|ه)\s+(?:دي|ده|المرفقة|اللي)|"
    r"(?:في|من|على)\s+(?:ال)?صور(?:ة|ه)|"
    r"(?:في|من)\s+(?:ال)?ملف|"
    r"\bpdf\b|بي\s*دي\s*اف|"
    r"(?:ال)?مستند(?:\s+(?:ده|المرفق))?|"
    r"حمّ?لت\s+(?:ال)?ملف|ارفع\s+(?:ال)?ملف|رفعت\s+(?:ال)?ملف"
    r")",
    re.I,
)
MISSING_FILE_REPLY = (
    "مفيش ملف أو صورة مرفقة مع الرسالة دي، فمش هجاوب من حاجة مش موجودة. "
    "ارفع الملف (PDF أو صورة) وأنا أقراه وأجاوب منه، أو اكتب السؤال نصًا."
)


def missing_attachment(text: str) -> str | None:
    """رسالة بتشاور على ملف ومفيش ملف مرفق؟ نرجّع الرد الصريح."""
    body = str(text or "").strip()
    if not body:
        return None
    if not _FILE_REFERENCE.search(body):
        return None
    return MISSING_FILE_REPLY

def clarifying_question(text: str) -> str | None:
    """بيرجّع سؤال توضيحي واحد لو السؤال ناقص، وإلا None."""
    words = _words(text)
    if not words:
        return None
    ambiguous = date_or_sum_question(text)
    if ambiguous:
        return ambiguous
    lowered = [word.lower() for word in words]
    content = [word for word in lowered if word not in _FILLER]

    if content and content[0] in SOLVE_COMMANDS and len(content) <= 1:
        return "ابعت نص المسألة أو أرقامها وأنا أحلها خطوة بخطوة."

    if len(content) <= 1 and content and (
            content[0].startswith("اعرب") or content[0].startswith("أعرب")):
        return "اكتب الجملة اللي عايز إعرابها."

    if len(content) <= 1 and content and content[0].startswith("ترجم"):
        return "اكتب النص اللي عايز ترجمته."

    if len(content) <= 1 and content and any(
            content[0].startswith(command) for command in _COMMANDS):
        return "تحب أشرح إيه بالظبط؟ اكتب الموضوع أو اسم الدرس وأنا أبدأ معاك."

    head = " ".join(content[:3])
    for question in _QUESTION_HEADS:
        normalised = " ".join(_words(question)).lower()
        if head.startswith(normalised) and len(content) <= len(normalised.split()):
            return "سؤالك ناقص: اكتب الكلمة أو المثال اللي عايز تسأل عنه."

    if content and content[0] in SOLVE_COMMANDS and not re.search(r"\d", text):
        if not any(word in content for word in ("معادلة", "مسألة", "سؤال", "تمرين")):
            return "ابعت نص المسألة أو أرقامها وأنا أحلها خطوة بخطوة."

    return None
