"""هل الرسالة بتسأل كيميت حاجة، ولا بتبعتله نص؟

قرار أحمد (١٦ ديسمبر ٢٠٢٦): بوابة الشرع والفتوى تشتغل لما الرسالة **تسأل**،
مش لما تكون بس فيها نص ديني. بوست دعوة أو حديث أو آية من غير سؤال هو كلام
بيبعته، مش استشارة مفتي، والرد عليه كأنه سؤال حكم غلط وقليل أدب.

الأمان ما اتخففش: اللي بيسأل لسه بياخد الكتب الأول، ولما مفيش مصدر بنقولها
صريح. اللي اتغيّر هو التحويل بس، مش الحكم.

مثال من رسايله الحقيقية: «مش أي حد ينفع يُبتلى...» و«الآيات دي من سورة
الشعراء» محتوى ديني بلا سؤال، و«حكم قراءة القرآن للحائض» و«نظرة حرام؟»
أسئلة فعلية.
"""
from __future__ import annotations

import re

from app import word_match

QUESTION_MARKS = ("؟", "?")

INTERROGATIVES = (
    "هل", "ايه", "إيه", "ايش", "إيش", "ليه", "ليش", "ازاي", "إزاي", "كيف",
    "امتى", "إمتى", "متى", "فين", "أين", "مين", "كام", "لماذا", "ماذا",
    "بتقول ايه", "يعني ايه", "معناها", "معناه", "حكمها", "حكمه", "دليلها",
)

ASKS = (
    "اشرحلي", "اشرح", "فسرلي", "فسر", "فسّر", "وضحلي", "وضح", "وضّح",
    "قولي", "قول لي", "عايز اعرف", "عايز أعرف", "عايز افهم", "عايز أفهم",
    "عرفني", "علمني", "دلني", "دلّني", "افتني", "افيدني", "صححلي",
    "راجعلي", "نبهني",
)

# «حكم قراءة القرآن للحائض» سؤال من غير علامة استفهام: صيغة طلب حكم.
# «الحكم لله» مش سؤال، عشان كده البادئة «ال» مش مسموحة هنا.
RULING_ASK = re.compile(
    r"(?:^|[\s،.:!؟])(?:ما\s+)?(?:حكم|أحكام|شروط|فتوى)\s+[\u0621-\u064A]")

# «حكم قراءة القرآن للحائض» سؤال من غير علامة استفهام: صيغة طلب حكم.
# «الحكم لله» مش سؤال، عشان كده البادئة «ال» مش مسموحة هنا.
RULING_ASK = re.compile(
    r"(?:^|[\s،.:!؟])(?:ما\s+)?(?:حكم|أحكام|شروط|فتوى)\s+[\u0621-\u064A]")

_COMPILED_INTERROGATIVES = tuple(re.compile(re.escape(word)) for word in INTERROGATIVES)
_COMPILED_ASKS = tuple(re.compile(re.escape(word)) for word in ASKS)

# كلمات الحكم: بترفع الحظر لو الرد نفسه بيحكم، حتى لو الرسالة مش سؤال.
_RULING = tuple(
    re.compile(re.escape(word))
    for word in ("حلال", "حرام", "واجب", "واجبة", "مستحب", "مكروه", "جائز",
                 "يجوز", "فريضة", "سنة", "بدعة", "حكم", "فتوى", "يجوزله")
)


def _asks_at_the_end(body: str) -> bool:
    """علامة الاستفهام بتحسب لما تكون في آخر الرسالة، مش وسط بوست منقول.

    بوستات الدعوة مليانة أسئلة بلاغية في نصّها («أقولك هتموت إمتى؟»)، ومش
    سؤال لكيميت. السؤال الحقيقي بيقفل الرسالة.
    """
    for mark in QUESTION_MARKS:
        position = body.rfind(mark)
        if position != -1 and position >= max(0, len(body) - 200):
            return True
    return False


ADDRESSES = ("عايزك", "عايز منك", "ممكن تقولي", "ممكن تقول لي", "ممكن تعمل",
             "ممكن تطلب", "ممكن تجيب", "ممكن تعملي", "ممكن تسأل",
             "ممكن تشرح", "ممكن توضح", "حضرتك", "يا كيميت", "كيميت")


def _addresses_kemet(body: str) -> bool:
    return any(word_match.word_in(word, body) for word in ADDRESSES)


def asks(text: str | None) -> bool:
    """الرسالة بتطلب حاجة من كيميت؟

    بوست دعوة منقول طويل ومليان أسئلة بلاغية مش طلب. الفرق بين اللي بيسأل
    واللي بيبعت: طلب صريح، أو نداء لكيميت، أو رسالة قصيرة سؤالها في آخرها.
    """
    body = str(text or "")
    if not body.strip():
        return False
    if any(word_match.contains(pattern, body) for pattern in _COMPILED_ASKS):
        return True
    if _addresses_kemet(body):
        return True
    if RULING_ASK.search(body):
        return True
    if len(body) <= 140:
        if _asks_at_the_end(body):
            return True
        if any(word_match.contains(pattern, body) for pattern in _COMPILED_INTERROGATIVES):
            return True
    return False


def asserts_ruling(text: str | None) -> bool:
    """الرد نفسه بيقول حكم؟ (يفرق عن مجرد ما يذكر كلام ديني.)"""
    body = str(text or "")
    return any(word_match.contains(pattern, body) for pattern in _RULING)
