"""طلبات الأدوات من كلام المستخدم — قراءة بس، وبلا موديل.

الفكرة: «الساعة كام؟» و«احسب ١٢*٨» و«ابحث عن كليوباترا» أسئلة ليها جواب
محدد من أداة، ومش محتاجة موديل يخمّن. الملف ده بيحوّل الكلام لاستدعاء أداة
وبيرجّع الجواب العربي جاهز، أو `None` لو الكلام مش طلب أداة (يسيبه للموديل).

كل الأدوات هنا قراءة: مفيش إرسال ولا كتابة ولا دفع.
"""
from __future__ import annotations

import re

from app import word_match
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app import tool_runner

# الساعة في مدينة تانية: «الساعة كام في لندن؟» كانت بتترد بوقت القاهرة
# (١٧ ديسمبر ٢٠٢٦).
CITY_TZ = {
    "لندن": "Europe/London", "باريس": "Europe/Paris", "برلين": "Europe/Berlin",
    "روما": "Europe/Rome", "مدريد": "Europe/Madrid", "امستردام": "Europe/Amsterdam",
    "موسكو": "Europe/Moscow", "اسطنبول": "Europe/Istanbul", "استنبول": "Europe/Istanbul",
    "نيويورك": "America/New_York", "واشنطن": "America/New_York",
    "شيكاغو": "America/Chicago", "لوس انجلوس": "America/Los_Angeles",
    "تورونتو": "America/Toronto", "دبي": "Asia/Dubai", "ابوظبي": "Asia/Dubai",
    "الرياض": "Asia/Riyadh", "جدة": "Asia/Riyadh", "مكة": "Asia/Riyadh",
    "المدينة": "Asia/Riyadh", "الكويت": "Asia/Kuwait", "الدوحة": "Asia/Qatar",
    "البحرين": "Asia/Bahrain", "مسقط": "Asia/Muscat", "بيروت": "Asia/Beirut",
    "عمان": "Asia/Amman", "بغداد": "Asia/Baghdad", "الخرطوم": "Africa/Khartoum",
    "طرابلس": "Africa/Tripoli", "تونس": "Africa/Tunis", "الجزائر": "Africa/Algiers",
    "الرباط": "Africa/Casablanca", "الدار البيضاء": "Africa/Casablanca",
    "القاهرة": "Africa/Cairo", "دمياط": "Africa/Cairo", "الاسكندرية": "Africa/Cairo",
    "طوكيو": "Asia/Tokyo", "بكين": "Asia/Shanghai", "دلهي": "Asia/Kolkata",
    "سيدني": "Australia/Sydney", "جاكرتا": "Asia/Jakarta", "كوالالمبور": "Asia/Kuala_Lumpur",
}
# «كام في الشهر الهجري؟» سؤال تحويل، وأداة التحويل موجودة (hijri.date) وكان
# بيرد بوقت القاهرة (١٧ ديسمبر ٢٠٢٦).
HIJRI_HINTS = ("هجري", "هجرى", "الهجري", "الهجرى", "هجرية", "هجريه")

TIME_HINTS = (
    "الساعة كام", "الساعه كام", "كام الساعة", "كام الساعه", "الوقت كام",
    "التاريخ كام", "النهاردة كام", "ايه الوقت", "إيه الوقت", "الوقت دلوقتي",
    "تاريخ النهاردة", "تاريخ اليوم", "النهاردة تاريخ", "اليوم كام",
)
CALC_HINTS = (
    "احسب", "احسبلي", "احسب لي", "كام يساوي", "كام يساوى", "ناتج", "كام يطلع",
    "جذر", "الجذر التربيعي", "كام؟", "كام ?",
)
SEARCH_HINTS = (
    "ابحث عن", "ابحثلي عن", "ابحث لي عن", "دور على", "دورلي على", "دور لي على",
    "هاتلي معلومات عن", "عايز اعرف عن", "عايز أعرف عن",
)
UNTIL_HINTS = (
    "باقي كام يوم", "فاضل كام يوم", "كام يوم على", "كام يوم فاضل", "باقي كام يوم على",
)
# «مين» لوحدها مش كفاية: «مين قال كده؟» سؤال عادي مش طلب ملخص.
SUMMARY_HINTS = ("مين هو", "مين هي", "ملخص عن", "قولي عن", "كلمني عن")
# أسئلة الأسعار والأخبار بتتغير كل يوم: بتروح للبحث مش للذاكرة.
NEWS_HINTS = ("أسعار", "اسعار", "سعر", "أخبار", "اخبار", "آخر أخبار", "اخر اخبار",
              "آخر الأنباء")
COUNT_HINTS = ("عد الكلمات", "عدد الكلمات", "كام كلمة", "عد كلمات", "عدد كلمات")
# التقويم والوارد: قراءة من تقويم جوجل/جيميل (بلا مفتاح ولا OAuth).
CALENDAR_HINTS = ("مواعيدي", "مواعيدى", "مواعيد النهاردة", "مواعيد النهارده",
                  "مواعيدي بكرة", "تقويمي", "التقويم", "جدول مواعيدي",
                  "عندي ايه بكرة", "عندي إيه بكرة")
SUBJECT_WORDS = ("كيمياء", "الكيمياء", "فيزياء", "الفيزياء", "أحياء", "الاحياء",
                 "الأحياء", "رياضيات", "الرياضيات", "نحو", "النحو", "بلاغة",
                 "البلاغة", "فقه", "الفقه", "تاريخ", "التاريخ", "جغرافيا",
                 "الجغرافيا", "إنجليزي", "انجليزي", "الانجليزي", "علوم",
                 "العلوم", "درس", "الدرس", "الامتحان", "امتحان")
INBOX_HINTS = ("الايميلات", "الإيميلات", "ايميلاتي", "إيميلاتي", "الوارد",
               "صندوق الوارد", "رسايل الميل", "الجيميل", "جيميل")
# حساب رمزي بخطوات (sandbox الرياضة): معادلة أو اشتقاق أو تكامل أو تبسيط.
SOLVE_HINTS = ("حل المعادلة", "حل معادلة", "احل المعادلة", "أحل المعادلة",
               "اشتق", "اشتقلي", "اشتقاق", "كامل الدالة", "تكامل",
               "بسّط", "بسط المقدار", "حلل المقدار", "حللي المعادلة")
# الجزء الرياضي: لاتيني وأرقام ورموز بس — عشان نطلّع التعبير من جملة عربية.
# أرقام ومتغيرات عربية كمان: «٢س + ٥ = ١٧» كانت بتتقصّ لـ«5 = 17»
_SOLVE_EXPRESSION = re.compile(r"[0-9A-Za-z\u0660-\u0669\u0633\u0635\u0639+\-*/^=().\s]{1,}")

# --- شكل الطلب: الكلمة المفتاحية لوحدها مش طلب -------------------------------
# «اسعار الكتب في المكتبة غالية» كلام، و«عايز أعرف أسعار الكتب» طلب. الفرق
# في شكل الجملة مش في مفرداتها: أمر، أو سؤال، أو علامة طلب صريحة، أو عبارة
# قصيرة بتسمّي الحاجة. جملة طويلة فيها أداة ربط تفضل كلام للموديل: أداة
# متفوّتة بتكلّفه سؤال تاني، وأداة غلط بترد على سؤال مش بتاعه.
REQUEST_MARKERS = ("عايز", "عاوز", "محتاج", "محتاجة", "ممكن", "قوللي", "قولي لي",
                   "وريني", "ورّيني", "اعمللي", "أريد", "اريد", "أطلب", "اطلب")
INTERROGATIVES = ("كام", "ايه", "إيه", "فين", "مين", "ليه", "ليش", "هل", "ازاي",
                  "إزاي", "امتى", "إمتى", "أنهي", "انهي")
IMPERATIVES = ("ابحث", "دور", "هات", "جيب", "احسب", "قول", "ورّي", "وري", "اعمل",
               "اكتب", "عد", "اذكر", "لخص", "اشرح", "فسر", "وضح", "قارن", "علل",
               "ترجم", "أعرب", "اعرب", "راجع", "افتح", "اقرا", "اقرأ")
CLAUSE_WORDS = ("قبل ما", "بعد ما", "عشان", "علشان", "لكن", "بس", "مش", "لو",
                "لما", "اللي")
# مفعول مش بيشاور على حاجة تتدوّر: «ابحث عن نفسك» مش بحث.
NON_REFERENTIAL = {"نفسي", "نفسك", "نفسنا", "نفسه", "حاجة", "حاجه", "شيء",
                   "شيئا", "حد", "أحد", "غيرك", "غيري", "كده", "ده", "دي"}


# تحويل وحدات: «حوّل ٥ كم لميل» — الحساب حتمي في الأداة، مش تقدير.
# الوحدة ممكن تكون كلمتين: «متر مربع»، «كيلو متر»، «درجة مئوية».
_UNIT_TOKEN = r"([^\s،.؟]+(?:\s+(?:مربع|مئوية|فهرنهايت|متر|جرام))?)"
_UNIT_CONVERT = re.compile(
    r"(?:حوّ?ل|تحويل)\s+(-?\d+(?:\.\d+)?)\s*(?:درجة\s+)?" + _UNIT_TOKEN
    + r"\s+(?:ل|الى|إلى|إلي)\s*ـ?\s*(?:درجة\s+)?" + _UNIT_TOKEN)
DATE_DIFF_HINTS = ("الفرق بين", "فرق الأيام", "كام يوم بين")
_TWO_DATES = re.compile(r"(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})")

def _has_request_shape(body: str) -> bool:
    # «عد الكلمات: <نص طويل>» طلب، والنص اللي بعد النقطتين هو المادة مش الجملة.
    if ":" in body:
        body = body.split(":", 1)[0].strip()
    words = body.split()
    if not words:
        return False
    # «ملخص عن X» و«قولي عن X» صيغ طلب صريحة، مش مجرد كلمات مفتاحية.
    if any(marker in body for marker in REQUEST_MARKERS + SUMMARY_HINTS):
        return True
    for question in INTERROGATIVES:
        if re.search(rf"(?:^|\s){re.escape(question)}(?:\s|\؟|\?|$)", body):
            return True
    first = words[0]
    if first.startswith("يا "):
        first = first[3:]
    if any(first.startswith(verb) for verb in IMPERATIVES):
        if len(words) > 6 or any(
                re.search(rf"(?:^|\s){re.escape(clause)}(?:\s|$)", body)
                for clause in CLAUSE_WORDS):
            return False
        return True
    return len(words) <= 4


def _referential(query: str) -> bool:
    """في حاجة معيّنة تتنسأل عنها؟ «عن نفسي» و«حاجة جديدة» مش موضوع بحث."""
    words = query.split()
    if words and words[0] in NON_REFERENTIAL:
        return False        # «عن نفسي…» و«عن حاجة…» مش موضوع بحث
    return any(word not in NON_REFERENTIAL and len(word) > 2 for word in words)


_EXPRESSION = re.compile(r"[-+*/()\d.\s]{3,}")
# أرقام عربية-هندية (٠١٢…) وفارسية (۰۱۲…) وفاصلة عشرية عربية: الحساب بيتحسب
# على الأرقام اللاتينية، فبنحوّلها قبل أي قراءة.
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫", "01234567890123456789.")
_PERCENT = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:%|٪|في المية|في الميه|بالمية|بالميه|في المائة)\s*"
    r"(?:من|من قيمة)\s*(\d+(?:\.\d+)?)"
)
_POWER = re.compile(r"(\d+(?:\.\d+)?)\s*(?:\*\*|\^|أس|اس)\s*(\d+(?:\.\d+)?)")
_ROOT = re.compile(r"(?:جذر|الجذر التربيعي(?:\s*ل[ـ]?)?)\s*(\d+(?:\.\d+)?)")
_THEN_SUB = re.compile(r"(?:وبعدين|بعدها|ثم)?\s*(?:اطرح|ناقص|اقل|أقل)\s*(\d+(?:\.\d+)?)")
_THEN_ADD = re.compile(r"(?:وبعدين|بعدها|ثم)?\s*(?:اجمع|زائد|زيادة)\s*(\d+(?:\.\d+)?)")
# مسائل الفلوس بالكلام: «معايا ٢٥٠ وصرفت ٣٧ و٨٥، فاضل كام؟»
_MONEY_HAVE = re.compile(r"معايا\s*(\d+(?:\.\d+)?)")
_MONEY_SPENT = re.compile(
    r"(?:صرفت|اشتريت|دفعت|خصم)\s*((?:\d+(?:\.\d+)?\s*(?:٪|%)?)"
    r"(?:\s*و\s*\d+(?:\.\d+)?\s*(?:٪|%)?)*)")
_MONEY_LEFT = ("فاضل", "الباقي", "باقي", "فضل")
# «٨٠٠ ناقص ٢٥٪» و«٥٠ زائد ١٠٪»: نسبة على المبلغ نفسه، مش رقم يتطرح.
_PERCENT_STEP = re.compile(
    r"(\d+(?:\.\d+)?)\s*(ناقص|اقل|أقل|زائد|زيادة|بعد ما زاد)\s*(\d+(?:\.\d+)?)\s*(?:٪|%|في المية|في الميه)")


# «ضرب ٧ في ٨» و«٨٠ ريال ÷ ٤»: كلامه هو. الكلمة اللي بين الرقمين (عملة أو
# وحدة) مش جزء من التعبير.
_WORD_TIMES = re.compile(r"ضرب\s*(\d+)\s*في\s*(\d+)")
# عملية بين رقمين مكتوبة بكلمة: ١٢ في ٨ · ١٤٤ مقسوم على ١٢ · ٧ زائد ٣.
_WORD_OP = re.compile(
    r"(\d+(?:\.\d+)?)\s*(في|ضرب|مقسوم(?:ة)?\s*على|زائد|ناقص)\s*(\d+(?:\.\d+)?)")
_UNIT_WORDS = ("ريال", "جنيه", "دولار", "يورو", "درهم", "متر", "سم", "كجم", "جرام",
               "لتر", "مللي", "ساعة", "دقيقة", "ثانية", "كيلو", "ألف", "الف")



# التعبير جزء من سؤال أكبر مش طلب حساب: «P(A∩B)=2/5» في سؤال احتمال مش
# «٢/٥ كام». الفرق إن الكلام اللي فاضل بعد ما نشيل التعبير طويل.
_REQUEST_WORDS = frozenset((
    "كام", "كم", "يساوي", "يساوى", "تساوي", "احسب", "احسبلي", "ناتج", "يطلع",
    "طلع", "هو", "هي", "ده", "دي", "بس", "طب", "من", "في", "على", "عن", "إلى",
    "الى", "و", "يا", "دلوقتي", "دلوقت", "النهاردة", "عايز", "اعرف", "أعرف",
    "قولي", "قول", "لي", "إيه", "ايه", "ممكن", "لو", "سمحت", "يبقى", "بقى",
))


def _is_fragment(body: str, expression: str) -> bool:
    """التعبير ده حتة من صيغة رياضية، مش العملية اللي السؤال عنها.

    «مقياس العدد المركب ٣ + ٤ت» التعبير فيه «3 + 4» وبعده حرف متغير،
    و«P(A∩B)=2/5» التعبير بعد علامة يساوي، و«(١١-١)» رقم شكل مش طرح.
    """
    start = body.find(expression)
    if start < 0:
        return False
    before = body[start - 1] if start > 0 else ""
    after = body[start + len(expression):start + len(expression) + 1]
    if not re.search(r"\d", expression):
        return True                      # «+» لوحدها مش عملية
    if expression.count("(") != expression.count(")"):
        return True                      # «+ 2)» من قوس مفتوح قبلها
    if after == "√" or before == "√":
        return True                      # ٢ − ٢√٣
    # أي حرف في أي لغة: «٤ت»، «٢س»، «٥ + ٥ω» (أوميجا يونانية).
    if re.match(r"[^\W\d_]", after) or re.match(r"[^\W\d_]", before):
        return True
    if before == "=":
        return True                      # P(A∩B)=2/5
    stripped = expression.strip()
    if stripped.startswith("(") and stripped.endswith(")"):
        return True                      # (٣٨-٤٢) و(١١-١) إحالة، مش عملية
    return False


def _leftover_ok(body: str, expression: str, limit: int = 4) -> bool:
    """الكلام اللي فاضل بعد التعبير قليل؟ لو كتير، السؤال مش عن التعبير."""
    rest = body.replace(expression, " ")
    rest = re.sub(r"[\d\s+\-*/^=٪%.,،:؛؟!()\[\]{}|]+", " ", rest)
    words = [w for w in rest.split() if w not in _REQUEST_WORDS and len(w) > 2]
    return len(words) <= limit


def _percent_step(text: str) -> str | None:
    found = _PERCENT_STEP.search(text)
    if not found:
        return None
    whole, word, share = found.group(1), found.group(2), found.group(3)
    sign = "+" if word in ("زائد", "زيادة", "بعد ما زاد") else "-"
    return f"{whole}{sign}{whole}*{share}/100"


def _math_from_words(text: str) -> str | None:
    # معادلة فيها مجهول مش عملية حساب: «[OH-] = 1×10⁻⁵» و«λ1 = 0.31 Å»
    # كانوا بيتخطفوا كـ«1*10» و«10**8» (١٧ ديسمبر ٢٠٢٦).
    if "=" in text and not _leftover_ok(text, "\x00", 3):
        return None
    times = _WORD_TIMES.search(text)
    if times:
        return f"{times.group(1)}*{times.group(2)}"
    # «١٢ في ٨ كام؟» و«١٤٤ مقسوم على ١٢» و«٧ زائد ٣»: العملية مكتوبة بكلمة
    # بين رقمين. لازم كلمة طلب (كام/؟) والباقي من الجملة قليل، عشان «عندي
    # ٣ كتب في ٤ رفوف» مايتحسبش من غير ما يطلب. (١٩ ديسمبر ٢٠٢٦.)
    if any(mark in text for mark in ("كام", "كم", "؟", "يساوي", "احسب")):
        words_op = _WORD_OP.search(text)
        # «٢٥٠٠ ناقص ٣٧٪» مش طرح ٣٧: النسبة ليها حسابها، فبنسيبها للفرع بتاعها.
        percent_after = bool(re.match(r"\s*(?:٪|%|في المية|في الميه)",
                                      text[words_op.end():])) if words_op else False
        if words_op and not percent_after and _leftover_ok(text, words_op.group(0), 3):
            left, op, right = words_op.group(1), words_op.group(2), words_op.group(3)
            op = op.split()[0]
            symbol = {"في": "*", "ضرب": "*", "مقسوم": "/", "مقسومة": "/",
                      "زائد": "+", "ناقص": "-", "على": "/"}.get(op, "")
            if symbol:
                return f"{left}{symbol}{right}"
    """مسائل مكتوبة بالكلام: «جذر ١٤٤» · «٢ أس ١٠» · «١٥% من ٨٠٠»."""
    have = _MONEY_HAVE.search(text)
    spent = _MONEY_SPENT.search(text)
    if have and spent and any(word in text for word in _MONEY_LEFT):
        start = have.group(1)
        paid = [n.strip() for n in spent.group(1).split("و") if n.strip()]
        if paid:
            # «صرفت ٣٥٪ منهم» نسبة من اللي معاه، مش ٣٥ جنيه: ٥٠٠−٣٥ كانت
            # بتطلع ٤٦٥ والإجابة الصح ٣٢٥ (١٧ ديسمبر ٢٠٢٦).
            parts = []
            for n in paid:
                if n.endswith(("٪", "%")):
                    share = n.rstrip("٪% ").strip()
                    parts.append(f"-{start}*{share}/100")
                else:
                    parts.append(f"-{n}")
            return start + "".join(parts)
    step = _percent_step(text)
    if step:
        return step
    root = _ROOT.search(text)
    if root:
        # «جذر٣ت» في عدد مركب مش جذر تربيعي لوحده: الرقم ملزوق بحرف متغير،
        # أو الجذر جزء من معادلة قبلها يساوي (١٧ ديسمبر ٢٠٢٦).
        # «جذر٣ ت»: بعده حرف متغير لوحده، يبقى جزء من عدد مركب مش جذر لوحده.
        tail = text[root.end():root.end() + 1]
        lone_letter = bool(re.match(r"[\u0621-\u064A](?=\s|$|[)،.:])",
                                    text[root.end():].lstrip()))
        before = text[root.start() - 1:root.start()]
        if (not re.match(r"[\u0621-\u064A]", tail) and not lone_letter
                and "=" not in text[:root.start()]
                and before not in ("(", "−", "-", "+", "*", "/")
                and not before.isdigit()):
            return f"{root.group(1)}**0.5"
    percent = _PERCENT.search(text)
    if percent:
        share, whole = percent.group(1), percent.group(2)
        expression = f"{whole}*{share}/100"
        # «صرفت ٢٠٪ من ٥٠٠، الباقي كام؟» مش سؤال عن النسبة، سؤال عن الباقي:
        # كان بياخد ١٠٠ والإجابة ٤٠٠ (١٧ ديسمبر ٢٠٢٦).
        if any(word in text[percent.end():] for word in _MONEY_LEFT):
            expression = f"{whole}-{whole}*{share}/100"
        rest = text[percent.end():]
        sub = _THEN_SUB.search(rest)
        if sub:
            expression += f"-{sub.group(1)}"
        else:
            add = _THEN_ADD.search(rest)
            if add:
                expression += f"+{add.group(1)}"
        return expression
    power = _POWER.search(text)
    if power:
        return f"{power.group(1)}**{power.group(2)}"
    return None
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_SHORT_DATE = re.compile(r"(?<![\d/])(\d{1,2})\s*[/\-]\s*(\d{1,2})(?![\d/])")


def _short_date(body: str) -> str | None:
    """«15/12» في سؤال عدّاد: أقرب ١٥ ديسمبر جاي، بصيغة ISO اللي الأداة تفهمها."""
    found = _SHORT_DATE.search(body)
    if not found:
        return None
    day, month = int(found.group(1)), int(found.group(2))
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return None
    today = datetime.now(ZoneInfo("Africa/Cairo")).date()
    for year in (today.year, today.year + 1):
        try:
            candidate = date(year, month, day)
        except ValueError:
            return None
        if candidate >= today:
            return candidate.isoformat()
    return None


def _looks_like_date(expression: str) -> bool:
    """«15/12» تاريخ · «596/1» قسمة. بنفرّق بالمدى، مش بالشكل."""
    if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", expression.strip()):
        return True
    found = re.fullmatch(r"(\d{1,2})[/\-](\d{1,2})", expression.strip())
    if found:
        first, second = int(found.group(1)), int(found.group(2))
        return 1 <= first <= 31 and 1 <= second <= 31
    return False


def _after(text: str, hints: tuple[str, ...]) -> str:
    for hint in hints:
        index = text.find(hint)
        if index >= 0:
            return text[index + len(hint):].strip(" ؟?:،.")
    return ""


# علامات الطالب: «×» و«÷» و«−» مش «*» و«/» و«-». «احسب ١٧ × ٢٣» ماكانش
# بيروح للحاسبة خالص (١٧ ديسمبر ٢٠٢٦).
MATH_SIGNS = {"×": "*", "÷": "/", "−": "-", "–": "-", "٫": ".", "٬": ""}


_UNIT_BETWEEN = re.compile(
    r"(?<=\d)\s*(?:ريال|جنيه|دولار|يورو|درهم|متر|سم|كجم|جرام|لتر|مللي|ساعة|دقيقة|ثانية|كيلو)\s*(?=[+\-*/])")


def _math_signs(text: str) -> str:
    for glyph, ascii_form in MATH_SIGNS.items():
        text = text.replace(glyph, ascii_form)
    # «٨٠ ريال ÷ ٤»: الوحدة بين الرقم والعملية مش جزء من التعبير.
    return _UNIT_BETWEEN.sub(" ", text)


SMALL_TALK_SHAPES = ("اخبارك", "أخبارك", "عامل ايه", "عاملة ايه", "ازيك", "إزيك",
                     "ازايك", "إزايك", "السلام عليكم", "صباح الخير", "مساء الخير",
                     "وحشتني", "انت مين", "أنت مين", "اخبار اليوم")


def detect(text: str | None) -> tuple[str, dict] | None:
    """الكلام ده طلب أداة؟ بيرجّع (اسم الأداة، المدخلات) أو None."""
    body = _math_signs(" ".join((text or "").split()).translate(_DIGITS))
    if not body:
        return None
    # سلام وسؤال عن الحال مش طلب أخبار: «اخبارك ايه» كان بيتبعت لبحث ويب
    # لأن «اخبار» جزء من «اخبارك». (١٩ ديسمبر ٢٠٢٦.)
    if len(body.split()) <= 4 and any(shape in body for shape in SMALL_TALK_SHAPES):
        return None
    lowered = body.lower()
    request_shape = _has_request_shape(body)
    # معادلة فيها كلام كتير مش طلب حساب: «[OH-] = 1×10⁻⁵ فإن [H+] يساوي»
    # كان بيتخطف كـ«1*10» (١٧ ديسمبر ٢٠٢٦).
    equation = "=" in body and not _leftover_ok(body, "\x00", 3)
    # بند امتحان: سؤال بيقف عند نقطتين أو «=» أو فيه اختيارات. ده سؤال كتاب،
    # مش طلب أداة - «من جدول التقويم: الحمض ثنائي الكربوكسيل» كان بيروح
    # لتقويم جوجل، و«من خطورة الأخبار الكاذبة:» لبحث ويب (١٧ ديسمبر ٢٠٢٦).
    # «مجموعة حل المعادلة ع⁴ = ١٦ في ك هي» مش بتقف عند نقطتين، وفيها يساوي
    # وحرف متغير، فهي جبر مش طلب حساب (١٧ ديسمبر ٢٠٢٦).
    algebra = ("=" in body and bool(re.search(r"(?:^|[\s(])(?:س|ص|ع|ن|ت|ف|ك|جـ|ل|م)\s*[\^²³⁴]?\s*=", body)))
    exam_item = (body.rstrip().endswith((":", "=")) or "......" in body
                 or "الاختيارات" in body or "اختر" in body or algebra)
    if exam_item:
        return None

    # سؤال الحكم الشرعي ماياخدش أداة فتوى على طول: بيدخل خط الاسترجاع عشان
    # كتبه تاخد أول فرصة، وبوابة الشريعة في app/api.py هي اللي تمنع الرد من
    # غير نص. أداة fatwa.lookup باقية، بس كاحتياطي بينادي عليه الموديل، مش
    # مدخل بيقفّل الطريق على الكتب. (قرار صاحب الحساب، ١٦ ديسمبر ٢٠٢٦.)
    # «هجري» كلمة كاملة، وسؤال تاريخ: «كام» لوحدها كانت كفاية إن سؤال منهج
    # يتحول لأداة التحويل (١٧ ديسمبر ٢٠٢٦).
    if (any(word_match.word_in(hint, body) for hint in HIJRI_HINTS)
            and any(hint in body for hint in ("تاريخ", "النهاردة", "التاريخ"))):
        today = datetime.now(ZoneInfo("Africa/Cairo")).date().isoformat()
        return ("hijri.date", {"date": today})

    def _city_mentioned(city: str, text: str) -> bool:
        # «الرياضه» فيها «الرياض»، و«سماع حصه الرياضه» مش سؤال عن الرياض.
        return bool(re.search(r"(?:^|[\s،:.])(?:ال)?" + re.escape(city)
                              + r"(?=$|[\s،.؟!])", text))

    city_zone = next(((city, zone) for city, zone in CITY_TZ.items()
                      if _city_mentioned(city, body)), None)
    # سؤال الساعة سؤال قصير عن اللحظة دي: «هتبدأ الساعة كام وتنتهي الساعة كام
    # عايز ظبط الجدول» خطة مذاكرة مش ساعة (رسالة صوتية حقيقية، ١٧ ديسمبر).
    clock_question = len(body.split()) <= 12
    if clock_question and any(hint in body for hint in TIME_HINTS):
        return ("time.now", {"timezone": city_zone[1] if city_zone else "Africa/Cairo"})
    # «الوقت في نيويورك كام؟» و«عايز أعرف الوقت في دبي»: الصياغة فيها مدينة
    # معروفة وكلمة وقت، ومش في القايمة الحرفية (١٧ ديسمبر ٢٠٢٦). الشرط على
    # المدينة مش على «في» لوحدها، عشان «درس الساعة في الفيزياء» يفضل درس.
    if clock_question and city_zone and re.search(
            r"(?:الساعة|الساعه|الوقت|التاريخ)\s+في", body):
        return ("time.now", {"timezone": city_zone[1]})

    if any(hint in body for hint in UNTIL_HINTS):
        found = _DATE.search(body)
        written = found.group(0) if found else _short_date(body)
        if written:
            return ("time.until", {"date": written, "timezone": "Africa/Cairo"})
        return None

    # مسائل الكلام المميزة (جذر/أس/نسبة/فلوس) بتتعرف من صياغتها، مش لازم
    # تكون مسبوقة بكلمة «احسب». بنطلب علامة سؤال عشان الجملة الخبرية
    # («نسبة ١٥٪ من الطلاب») ماتتحولش لحساب من غير طلب.
    written = _math_from_words(body)
    if written:
        marked = any(mark in body for mark in
                     ("كام", "فاضل", "الباقي", "باقي", "احسب", "يساوي", "؟"))
        # «٢٥٪ من ٨٠» مفيهاش كلمة طلب، وهي مسألة حساب. بنحسبها لو الكلام
        # اللي فاضل بعد أرقامها وعملياتها قليل — مش بنخطف سؤال حقيقي فيه رقم.
        leftover = re.sub(r"[\d\s\+\-*/^=٪%.,،]+", " ", body)
        for word in ("من", "في", "أس", "جذر", "التربيعي", "يساوي", "كام", "احسب",
                     "ضرب", "قسمة", "زائد", "ناقص"):
            leftover = leftover.replace(word, " ")
        leftover_words = [w for w in leftover.split() if len(w) > 1]
        if ((marked or len(leftover_words) <= 3) and _leftover_ok(body, written)
                and not _is_fragment(body, written)):
            return ("math.calc", {"expression": written})

    for hint in SOLVE_HINTS:
        hits = list(word_match.finditer(re.compile(re.escape(hint)), body))
        if hits:
            rest = body[hits[0].end():]
            found = _SOLVE_EXPRESSION.search(rest) or _SOLVE_EXPRESSION.search(body)
            if found:
                expression = " ".join(found.group(0).split()).strip(" .،؟")
                if expression:
                    operation = "auto"
                    if "اشتق" in hint:
                        operation = "diff"
                    elif "تكامل" in hint or "كامل" in hint:
                        operation = "integrate"
                    elif "بسّط" in hint or "بسط" in hint:
                        operation = "simplify"
                    return ("math.sandbox",
                            {"expression": expression, "op": operation})

    if any(hint in body for hint in CALC_HINTS):
        written = _math_from_words(body)
        if written:
            return ("math.calc", {"expression": written})
        candidate = _after(body, CALC_HINTS)
        found = _EXPRESSION.search(candidate) or _EXPRESSION.search(body)
        if found and any(op in found.group(0) for op in "+-*/"):
            expression = found.group(0).strip(" .،؟")
            if (_leftover_ok(body, expression) and not _is_fragment(body, expression)
                    and not equation):
                return ("math.calc", {"expression": expression})

    # «17*23 كام؟» · «كام 17*23؟»: التعبير قبل كلمة السؤال أو بعدها، مش بعد الهينت بس.
    _markers = ("كام", "؟", "يساوي", "يساوى", "تساوي", "احسب")
    if (not any(hint in body for hint in CALENDAR_HINTS + INBOX_HINTS)
            and (any(mark in body for mark in _markers)
                 or re.search(r"\d\s*[+\-*/]\s*[\d(]", body))):
        found = _EXPRESSION.search(body)
        expression = found.group(0).strip(" .،؟") if found else ""
        # «٨٠ ريال ÷ ٤» مفيهاش كلمة سؤال، وهي عملية حساب صريحة. بنحسبها لو
        # التعبير هو معظم الرسالة.
        # «٣ × (٤ + ٥)» ستة أجزاء، وكانت بتتقفل عند أربعة (١٧ ديسمبر ٢٠٢٦).
        bare_ok = (len(expression.split()) <= 6 and len(body.split()) <= 8
                   and _leftover_ok(body, expression)
                   and not _is_fragment(body, expression))
        if (len(expression) >= 3
                and re.search(r"\d\s*[+\-*/]\s*[\d(]", expression)
                and not (_looks_like_date(expression) and "=" not in body)
            and not equation
            and (bare_ok
                 or (any(mark in body for mark in _markers)
                     and _leftover_ok(body, expression, 6)
                     and not _is_fragment(body, expression)))):
            return ("math.calc", {"expression": expression})

    # حتمي: تحويل وحدة وتاريخين. مش محتاج «صيغة طلب» — الصياغة نفسها كافية.
    converted = _UNIT_CONVERT.search(body)
    if converted:
        return ("units.convert", {"value": converted.group(1),
                                  "from": converted.group(2),
                                  "to": converted.group(3)})

    if any(hint in body for hint in DATE_DIFF_HINTS):
        found = _TWO_DATES.findall(body)
        if len(found) >= 2:
            return ("dates.diff", {"start": found[0], "end": found[1]})
        return None

    # جملة طويلة بتذكر «التقويم» أو «الوارد» وبتتكلم عن حاجة تانية مش طلب
    # قراءة: القاعدة اللي الكامبين حددها إن الرسالة القصيرة هي اللي بتعدّي.
    # «التقويم» ليها معنيين: تقويم المواعيد، وتقويم الدرس/الامتحان. لو جنبها
    # اسم مادة، دي حصة مش طلب قراءة مواعيد. (١٧ ديسمبر ٢٠٢٦)
    subject_beside = any(word in body for word in SUBJECT_WORDS)
    short_request = request_shape and len(body.split()) <= 8
    if (short_request and not subject_beside
            and any(word_match.word_in(hint, body) for hint in CALENDAR_HINTS)):
        days = 1 if ("النهاردة" in body or "النهارده" in body) else 7
        if "بكرة" in body or "بكره" in body:
            days = 2
        return ("assistant.calendar", {"days": days})

    # «الحديث الوارد في كذا» في كتاب حديث مش صندوق وارد. الكلمة نفسها موجودة
    # في الحالتين، والفاصل هو الكلام اللي حواليها.
    hadith = any(word_match.word_in(word, body) for word in ("حديث", "أحاديث", "احاديث"))
    if short_request and not hadith and any(word_match.word_in(hint, body)
                                            for hint in INBOX_HINTS):
        return ("assistant.inbox", {"limit": 5, "query": ""})

    if request_shape and any(word_match.word_in(hint, body) for hint in NEWS_HINTS):
        topic = body
        for hint in sorted(SEARCH_HINTS, key=len, reverse=True):
            topic = topic.replace(hint, " ")
        topic = " ".join(topic.split()).strip(" ؟?:،.")
        if topic and _referential(topic):
            # البحث العام أول (بيمشي على DuckDuckGo lite وبيرجع للأخبار لو رفض)
            return ("web.search", {"query": topic, "limit": 5})
        return None

    if request_shape and any(hint in body for hint in SUMMARY_HINTS):
        title = _after(body, SUMMARY_HINTS)
        if title and len(title) <= 60:
            return ("web.wiki_summary", {"title": title})

    bare_who = re.match(r"^(?:مين|ايه هو|إيه هو)\s+(\S.{1,40})$", body)
    if request_shape and bare_who and not body.startswith(("مين قال", "مين اللي", "مين هو اللي")):
        return ("web.wiki_summary", {"title": bare_who.group(1).strip(" ؟?:،.")})

    # طلب صريح لويكيبيديا بيفضل ويكيبيديا؛ أي طلب بحث عام بيروح لمحرك
    # البحث العام، وويكيبيديا بتبقى مصدر من ضمن مصادره.
    if request_shape and ("ويكيبيديا" in body or "wikipedia" in lowered):
        tail = body.split("عن", 1)[1] if "عن" in body else body.split("ويكيبيديا", 1)[-1]
        for word in ("ويكيبيديا", "wikipedia"):
            tail = tail.replace(word, " ")
        tail = " ".join(tail.split()).strip(" ؟?:،.")
        if tail:
            return ("web.wikipedia", {"query": tail, "limit": 3})
        return None

    if request_shape and any(_whole_word(hint, body) for hint in SEARCH_HINTS):
        query = _after(body, SEARCH_HINTS)
        if query and _referential(query):
            return ("web.search", {"query": query, "limit": 5})
        return None

    if request_shape and any(hint in body for hint in COUNT_HINTS):
        # العدّ بيعدّ نص المستخدم نفسه: بعد نقطتين أو بين علامتي تنصيص.
        # «كام كلمة في الجملة دي بتعبر عن الحزن؟» سؤال عن معنى، مش عدّ.
        quoted = re.search(r"[\"«](.{2,}?)[\"»]", body)
        hint = next(h for h in COUNT_HINTS if h in body)
        raw = body[body.find(hint) + len(hint):]
        if quoted:
            return ("text.wordcount", {"text": quoted.group(1).strip()})
        if raw.lstrip().startswith(":"):
            tail = raw.lstrip()[1:].strip(" .،؟")
            if len(tail) >= 2:
                return ("text.wordcount", {"text": tail})
        return None      # محتاج نص من المستخدم نفسه

    if "wikipedia" in lowered:
        return None
    return None


async def handle(text: str | None) -> str | None:
    """جواب عربي جاهز لو الكلام طلب أداة، أو None لو مش كده."""
    detected = detect(text)
    if detected is None:
        return None
    name, payload = detected
    result = await tool_runner.run_read_tool(name, payload)
    if name == "fatwa.lookup" and not result.get("found", True):
        # أداة الفتوى مالقيتش حاجة: النتيجة دي مفيهاش لا رابط ولا نص فتوى،
        # فلو رجّعناها للطالب يقف عند «ملقيتش فتوى» والسؤال يضيع. بنسيبه
        # للموديل يجاوب بهداية دار الإفتاء ومصدره.
        return None
    return str(result.get("message") or "") or None

_AR_LETTER = "\u0621-\u064A"


def _whole_word(word: str, text: str) -> bool:
    """كلمة كاملة: «اخبارك ايه» مش طلب أخبار، فيها «اخبار» جوّه «اخبارك».

    (١٩ ديسمبر ٢٠٢٦ — «اخبارك ايه» كان بيتبعت لبحث ويب.)
    """
    core = str(word or "").strip()
    if not core:
        return False
    return re.search(f"(?<![{_AR_LETTER}])" + re.escape(core)
                     + f"(?![{_AR_LETTER}])", text) is not None
