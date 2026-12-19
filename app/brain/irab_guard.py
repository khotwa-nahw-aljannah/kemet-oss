"""حارس الإعراب: بيمنع إعراب متناقض يوصل للطالب.

الحارس ده مش بيصحّح الإعراب ومش بيخمّن: لو لقى تناقض بين اللي الرد بيقوله
وبين شكل الكلمة في الجملة، بيرجّع سطر رفض صريح بدل ما الطالب يحفظ غلط.
(١٩ ديسمبر ٢٠٢٦ — قياس حي على ١٠ جمل: ٥ ردود غلط بثقة.)
"""

import re

REFUSAL = (
    "الإعراب اللي طلع مش متسق مع الجملة، ومش هأديه لك غلط. "
    "اسألني عن القاعدة نفسها (زي: علامات رفع الفاعل) وأنا أجبها من كتابك."
)

HARAKA = {"\u064f": "رفع", "\u064e": "نصب", "\u0650": "جر"}
TANWEEN = {"\u064c": "رفع", "\u064b": "نصب", "\u064d": "جر"}

ROLES = (
    "فاعل", "نائب فاعل", "مبتدأ", "مفعول به", "خبر", "اسم كان", "خبر كان",
    "اسم إن", "خبر إن", "منادى", "مضاف إليه", "حال", "تمييز",
)

CASE_WORDS = ("مرفوع", "منصوب", "مجزوم", "مجرور")


def strip_marks(text: str) -> str:
    """يشيل الحركات والتطويل ويوحّد الألف والياء — للمطابقة بس."""
    out = []
    for ch in str(text or ""):
        code = ord(ch)
        if 0x064B <= code <= 0x0652 or code == 0x0670 or code == 0x0640:
            continue
        if ch in "\u0623\u0625\u0622":
            out.append("\u0627")
        elif ch == "\u0649":
            out.append("\u064a")
        else:
            out.append(ch)
    return "".join(out)


def looks_like_irab(question: str) -> bool:
    q = strip_marks(question)
    return "اعرب" in q or "اعراب" in q


def target_word(question: str) -> str:
    """الكلمة المسؤول عنها بحركاتها: اللي بين «» أو اللي بعد «كلمة»."""
    text = str(question or "")
    start = text.find("\u00ab")
    end = text.find("\u00bb", start + 1) if start != -1 else -1
    if start != -1 and end > start + 1:
        return text[start + 1:end].strip()
    marker = "كلمة "
    idx = text.find(marker)
    if idx != -1:
        rest = text[idx + len(marker):].split()
        if rest:
            return rest[0].strip(" ,.:;!?")
    return ""


def final_case(word: str) -> str:
    """حالة آخر الكلمة من شكلها: رفع/نصب/جر، أو فاضي لو مش معروف."""
    text = str(word or "").strip()
    if not text:
        return ""
    stripped = strip_marks(text)
    # علامات الفرع بتحكم قبل الحركة: «المعلمانِ» آخرها كسرة على النون
    # وحالتها رفع بالألف، فلو قرى الحركة بس كان هيقول جر.
    if stripped.endswith(("ون", "وا", "ان")):
        return "رفع"
    if stripped.endswith("ين"):
        # «ين» بتكون نصب أو جر، ومش هنحكم من غير جملة.
        return ""
    # التنوين بيتقرا من آخر تلات حروف قبل أي حرف عادي: «جميلًا» آخرها ألف،
    # والفتحة قبلها، فلو قفشنا على الألف الأول كنا هنرجّع فاضي.
    tail = text[-3:]
    for mark, case in TANWEEN.items():
        if mark in tail:
            return case
    for ch in reversed(text):
        if ch in HARAKA:
            return HARAKA[ch]
        if ch.isalpha() or ch == "\u0621":
            break
    return ""


def resolve_target(question: str) -> str:
    """لو الكلمة بين «» من غير حركات، ناخد نسختها من الجملة بحركاتها."""
    target = target_word(question)
    if not target or final_case(target):
        return target
    wanted = strip_marks(target)
    if not wanted:
        return target
    for token in str(question or "").split():
        bare = strip_marks(token).strip(" ,.:;!?()\u00ab\u00bb")
        if not bare:
            continue
        if bare == wanted or (len(bare) > len(wanted) and bare.startswith(wanted)):
            if final_case(token):
                return token.strip(" ,.:;!?()\u00ab\u00bb")
    return target


def _strip_with_map(text: str) -> tuple[str, list[int]]:
    """النص من غير حركات + خريطة لكل حرف بمكانه في الأصل."""
    out: list[str] = []
    places: list[int] = []
    for index, ch in enumerate(str(text or "")):
        piece = strip_marks(ch)
        if piece:
            out.append(piece)
            places.append(index)
    return "".join(out), places


def target_segment(answer: str, target: str, before: int = 70, after: int = 160) -> str:
    """الحتة اللي بتتكلم عن الكلمة نفسها: حواليها بس، مش الرد كله.

    الردود الصح بتحكي القاعدة وتعدّي على أدوار تانية (كان يرفع المبتدأ
    وينصب الخبر)؛ الحكم لازم يكون على الجملة اللي بتخص الكلمة.
    """
    bare = strip_marks(target)
    if not bare:
        return ""
    stripped, places = _strip_with_map(answer)
    at = stripped.find(bare)
    if at == -1:
        return ""
    real = places[at]
    return str(answer)[max(0, real - before): real + after]


def claimed_roles(text: str) -> list:
    stripped = strip_marks(text)
    found = []
    for role in ROLES:
        if strip_marks(role) in stripped and role not in found:
            found.append(role)
    return found


def _subsumed(roles: list) -> list:
    """«خبر» مش دور تاني لما «خبر كان» موجود."""
    kept = []
    for role in roles:
        if any(role != other and strip_marks(role) in strip_marks(other)
               for other in roles):
            continue
        kept.append(role)
    return kept


def check(question: str, answer: str) -> str:
    """سطر الرفض لو الإعراب متناقض أو مش إعراب أصلًا، وإلا فاضي."""
    try:
        text = str(answer or "")
        if not looks_like_irab(question) or not text.strip():
            return ""
        if "مش لاقي" in text:
            return ""
        target = resolve_target(question)
        segment = target_segment(text, target)
        if not segment:
            # الكلمة مكتوبة بحركات تانية في الرد: ناخد أول سطر فيه دور إعرابي.
            for line in text.splitlines():
                if claimed_roles(line):
                    segment = line.strip()[:220]
                    break
        if not segment:
            # الكلمة مش مذكورة خالص: لو الرد فيه كلام إعراب يبقى بيشرح
            # قاعدة، ولو مفيهوش يبقى مش إعراب أصلًا.
            if any(word in strip_marks(text) for word in CASE_WORDS):
                return ""
            return REFUSAL
        stripped_segment = strip_marks(segment)
        roles = _subsumed(claimed_roles(segment))
        if not roles and not any(word in stripped_segment for word in CASE_WORDS):
            return REFUSAL
        if len(roles) >= 2:
            return REFUSAL
        if "مرفوع" in stripped_segment and "منصوب" in stripped_segment:
            return REFUSAL
        bare_target = strip_marks(target)
        if bare_target and re.search("يا\\s*" + re.escape(bare_target), strip_marks(question)):
            if "منادى" not in strip_marks(text):
                return REFUSAL
        case = final_case(target)
        if case == "رفع" and "منصوب" in stripped_segment:
            return REFUSAL
        if case == "نصب" and "مرفوع" in stripped_segment:
            return REFUSAL
        return ""
    except Exception:
        return ""
