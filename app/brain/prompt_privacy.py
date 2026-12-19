"""تنقية كتلة الذاكرة/العلاقات قبل ما تروح لمزوّد بيتدرّب على الداتا.

المشكلة اللي بيحلها (١٧ ديسمبر ٢٠٢٦): `server_privacy.redact` بيشيل أرقام
وإيميلات ومعرّفات بس. فجملة زي «أخويا اسمه محمد، في ٣ ثانوي» كانت بتعدّي زي
ما هي، واسم طالب قاصر يوصل لمزوّد بيستخدم الداتا في التدريب.

القاعدة: **الحقيقة تفضل، الاسم يمشي.** «أخوك في ٣ ثانوي» معلومة نافعة،
«محمد» مش محتاجة حد برّه يعرفها.

مفيش كشف أسماء بالذكاء هنا: الأسماء بتتاخد من مواضعها المعروفة في النص نفسه
(«اسمه/اسمها/…» و«الاسم — العلاقة»)، وبعدها بتتشال من كل الكتلة. أي اسم
مالوش موضع معروف مايتشالش، ولذلك فيه `leaks()` بترجّع True لو لسه فيه موضع
اسم متبقّي — واللي بيقرا النتيجة بياخد قرار الرفض، مش يعدّيها.
"""

from __future__ import annotations

import re

# «اسمه محمد» · «اسمها فاطمة» · «أخويا اسمه كريم» · «اسم أبي حسن»
NAME_INTRO = re.compile(
    r"(اسم(?:ه|ها|هم|هن|ك|ي)?|اسم\s+(?:أبي|ابي|أمى|امي|والدي|والدتي|أخويا|اخويا|أختى|اختي))"
    r"\s+([\u0621-\u064A]{2,})"
)
# سطر العلاقات: «محمد — أخوك» أو «محمد: أخ»
RELATION_LINE = re.compile(r"^\s*([\u0621-\u064A]{2,})\s*[—\-:]\s*(.+)$")
# اقتباس كلام الطالب: «من كلامك: «...»»
STUDENT_QUOTE = re.compile(r"من كلامك\s*:\s*«[^»]*»")

PLACEHOLDER = "[اسم]"


def _plain(text: str) -> str:
    """توحيد الهمزات والتشكيل للمطابقة بس."""
    body = re.sub(r"[\u064B-\u0652\u0670]", "", str(text or ""))
    return re.sub(r"[\u0622\u0623\u0625\u0671]", "\u0627", body)


def names_in(text: str) -> list[str]:
    """الأسماء اللي النص نفسه بيدل على موضعها."""
    found: list[str] = []
    for match in NAME_INTRO.finditer(str(text or "")):
        name = match.group(2).strip()
        if name and name not in found:
            found.append(name)
    for line in str(text or "").splitlines():
        match = RELATION_LINE.match(line)
        if match:
            name = match.group(1).strip()
            if name and name not in found and name not in ("اسم", "الاسم", "ملاحظة"):
                found.append(name)
    return found


def _replace_whole(text: str, name: str) -> str:
    """يشيل الاسم ككلمة كاملة (مش جوّه كلمة أطول)، مع تجاهل التشكيل."""
    plain = _plain(text)
    target = _plain(name)
    if not target:
        return text
    out: list[str] = []
    index = 0
    while True:
        at = plain.find(target, index)
        if at < 0:
            out.append(text[index:])
            break
        before = plain[at - 1] if at > 0 else " "
        after_at = at + len(target)
        after = plain[after_at] if after_at < len(plain) else " "
        boundary = (not before.isalpha()) and (not after.isalpha())
        out.append(text[index:at])
        out.append(PLACEHOLDER if boundary else text[at:after_at])
        index = after_at
    return "".join(out)


def redact_block(text: str) -> str:
    """كتلة الذاكرة/العلاقات: الاقتباسات بتتشال والأسماء بتتبدّل بمكانها."""
    body = str(text or "")
    if not body:
        return ""
    body = STUDENT_QUOTE.sub("", body)
    for name in names_in(body):
        body = _replace_whole(body, name)
    return body


def leaks(text: str) -> bool:
    """لسه فيه حاجة بتدل على اسم؟ (موضع اسم متبقّي أو اقتباس كلام طالب)"""
    body = str(text or "")
    if not body:
        return False
    if STUDENT_QUOTE.search(body):
        return True
    for match in NAME_INTRO.finditer(body):
        if match.group(2).strip() not in ("", PLACEHOLDER):
            return True
    return False


# ---------------------------------------------------------------- التوجيه
# §3.8 من المواصفات: مزوّدين مختلفين، وعود مختلفة.
NO_TRAIN = ("cloudflare", "groq")
TRAIN = ("gemini",)
OPEN = ("kilo", "horde", "pollinations", "custom", "ovh", "ollama-local")


def provider_class(key: str) -> str:
    """no_train · train · open — والمجهول بياخد أوسع وعد (train)."""
    name = str(key or "").strip().lower()
    if name in NO_TRAIN:
        return "no_train"
    if name in OPEN:
        return "open"
    return "train"


OWNER_LINE = re.compile(r"صاحبك اسمه[^\n]*\n?")


def for_provider(messages, provider_class_name: str, known_names=()):
    """الرسائل اللي تتبعت للمزوّد ده: None يعني «مينفعش تتبعت».

    `no_train` بياخد الرسائل زي ما هي (الاسم والعلاقات مسموحين). أي مزوّد
    تاني بياخد نسخة مفيهاش اسم صاحب الحساب ولا أسماء الغير ولا اقتباس كلام
    الطالب.

    `known_names` = الأسماء اللي إحنا متأكدين منها (اسم صاحب الحساب وأسماء
    العلاقات من الداتابيز). بعد التنقية، لو أي اسم منهم لسه ظاهر في أي رسالة،
    الرسائل مش بتتبعت أصلًا — لأن التنقية بتمسك الأسماء اللي ليها موضع
    معروف بس، والاسم اللي بييجي في النص من غير «اسمه» ماينفعش نخمّنه.
    """
    if provider_class_name == "no_train":
        return messages
    known = [_plain(name).strip() for name in (known_names or ()) if str(name).strip()]
    out = []
    for message in messages:
        text = str((message or {}).get("text") or "")
        clean = OWNER_LINE.sub("", text)
        clean = redact_block(clean)
        if leaks(clean):
            return None
        plain = _plain(clean)
        for name in known:
            if len(name) >= 3 and name in plain:
                return None
        out.append({**(message or {}), "text": clean})
    return out
