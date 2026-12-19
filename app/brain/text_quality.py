"""جودة النص الممسوح: جملة الكتاب التالفة مش إجابة ومش استشهاد.

الكتب في الفهرس نتاج OCR، وجزء من الصفحات طلّع منها كلام مش عربي سليم:
«السبب بيان مع، واجب إدغام فيها كلمة»، «المشبهدائاام هو له والمستعار»،
«177ى جع نضف قطرها». الجملة دي بتوصل للطالب كـ«أقرب نص من الكتاب»،
فيتعلّم حاجة غلط. (١٧ ديسمبر ٢٠٢٦.)

القياس على ٤٦ حالة قروا بالإيد (near-passage-audit): الفحص ده بيمسك
١٩ من ٣١ التالفة، وبيعلّم ٣ من ١٥ السليمة. الاتناشر اللي بيفوتوه
ترتيب مقلوب وكلمات متقراة غلط بحروف عربية سليمة — مفيش قاعدة حروف
بتمسكهم، ونموذج اللغة مش في التطبيق. علشان كده أي شك = رفض، مش اقتباس.
"""
from __future__ import annotations

import re

DIACRITICS = re.compile("[\u064B-\u0652\u0670\u06D6-\u06ED]")

# أثر ماسح ضوئي: أقواس مركّبة، أعمدة، خطوط مائلة، علامات نشر، تطويل، شرطة سفلية.
DEBRIS = ("(((", ")))", "|", "\\", "©", "®", "\u0640", "¤", "_")

# حرف لاتيني ملزوق بعربي: «اختبارEnglish».
GLUE = re.compile(r"[\u0621-\u064A][A-Za-z]|[A-Za-z][\u0621-\u064A]")

# حرف متكرر تلات مرات: «دائاام» بعد شيل التشكيل بتفضل «ئاا».
TRIPLE = re.compile(r"([\u0621-\u064A])\1\1")

# «دائاام»: حرفان متطابقان من حروف العلة في كلمة واحدة. مش عربي سليم.
DOUBLE = re.compile(r"([\u0627\u0648\u064A\u0647])\1")

# رقم ملزوق بنقطتين أو شرطة: «كلمة -8:».
DIGIT_PUNCT = re.compile(r"[0-9\u0660-\u0669]\s*[:؛]|[-–]\s*[0-9\u0660-\u0669]")

# رقم من ٣ أرقام أو أكتر وسط الكلام. السنة ليها سياقها.
BARE_NUMBER = re.compile(r"(?<![\d(])\b\d{3,}\b(?![\d)])")
YEAR_CONTEXT = ("عام", "سنة", "سنه", "سنة", "هجرية", "هجريه", "ميلادية", "ميلاديه")

MIN_SENTENCE_CHARS = 25
MAX_SINGLE_LETTER_RATIO = 0.15
MAX_SHORT_RUN = 5


def normalise(sentence: str) -> str:
    return DIACRITICS.sub("", str(sentence or "")).strip()


def _tokens(text: str) -> list[str]:
    return [w for w in re.split(r"[^A-Za-z\u0621-\u064A0-9]+", text) if w]


def verdict(sentence: str) -> tuple[bool, str]:
    """(صالحة؟، السبب). السبب فاضي لو الجملة صالحة."""
    raw = str(sentence or "")
    if len(raw.strip()) < MIN_SENTENCE_CHARS:
        return False, "قصيرة"
    for mark in DEBRIS:
        if mark in raw:
            return False, "أثر مسح"
    body = normalise(raw)
    if GLUE.search(body):
        return False, "حروف ملزوقة"
    if TRIPLE.search(body) or DOUBLE.search(body):
        return False, "حرف مكرر"
    if DIGIT_PUNCT.search(body):
        return False, "أرقام في وسط الكلام"
    # 18 Dec 2026 - رقم طويل واقع وسط جملة عربية بلا وحدة ولا سياق = أثر مسح،
    # والجملة مش اقتباس مهما كانت كلماتها: «والقاعدة 11258 المتفاعلين».
    # السنّة مستثناة، لأن «عام 1785» كلام سليم.
    for match in BARE_NUMBER.finditer(body):
        before = body[max(0, match.start() - 14):match.start()]
        if any(mark in before for mark in YEAR_CONTEXT):
            continue
        return False, "رقم غريب في وسط الجملة"
    tokens = _tokens(body)
    if not tokens:
        return False, "مفيش كلمات"
    # ١٨ ديسمبر ٢٠٢٦ — حرف عربي ورقم في نفس الكلمة = تلف مسح، مش كلمة.
    # «م1ن الأدلة الكبميائية يلزم للتعرف على نقطة انتهاء التفاعل بين الحمض
    # والقاعدة» عدّت كل البوابات واتقتبست كإجابة عن «الفرق بين الحمض
    # والقاعدة» لما وسّعنا المقاطع، والكلمة الأولى فيها «١» وسط الحروف.
    for token in tokens:
        if re.search(r"[\u0621-\u064A]", token) and re.search(r"[0-9]", token):
            # سنة ملزوقة في الكلمة اللي بعدها مش تلف: «فى عام 1785هو أول من
            # ربط بين أنواع الصخور» جملة سليمة (اختبار موجود من قبل كده).
            if re.fullmatch(r"(?:1[0-9]{3}|20[0-9]{2})[\u0621-\u064A]+", token):
                continue
            return False, "حرف ورقم في كلمة"
    single = sum(1 for w in tokens if len(w) == 1 and re.fullmatch(r"[\u0621-\u064A]", w))
    if single / len(tokens) > MAX_SINGLE_LETTER_RATIO:
        return False, "حروف مقطّعة"
    run = longest = 0
    for token in tokens:
        if len(token) <= 2:
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    if longest >= MAX_SHORT_RUN:
        return False, "كلمات مقطوعة"
    return True, ""


def usable(sentence: str) -> bool:
    return verdict(sentence)[0]


UNREADABLE_PAGE = ("الصفحة دي مش مقروءة عندي — المسح الضوئي طلّع منها حروف "
                   "مش عربية. مش معنى كده إن الكتاب مافيهوش الإجابة.")
