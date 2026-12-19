"""Arabic number words as figures: the closed class, read as one grammar.

A figure written in words is still a figure. The old reader knew a short table
and added what it found, so «مية ألف» came out as 1100 and every word outside
the table («تلات», «مليار», «نص مليون») was not a figure at all.

This module reads a run of number words the way the language composes them:

* a group below a thousand is built additively («خمسة وعشرين» = 25), a unit
  before «مية» multiplies it («تلات مية» = 300), a unit before «عشر» is a teen;
* a multiplier (ألف, مليون, مليار, تريليون) multiplies the group in front of
  it, or 1 when nothing is there («ألف» = 1000, «مية ألف» = 100000), and a
  bigger multiplier after a smaller one multiplies the total («ألف مليون»);
* a fraction (نص, ربع, تلت) counts only against a multiplier or a number
  («نص مليون» = 500000, «مليون ونص» = 1500000); a fraction on its own is
  ordinary speech;
* a fractional result is rounded down to its integer.

Every figure is placed in one of two tiers by the words around it, never by
the value:

* ``hard``: money, a percentage, a date or a year, or a figure sitting next to
  a product or a named company. Wrong here, a student can act on it.
* ``soft``: a bare number word with no price noun and no named entity
  («في تلات حاجات لازم تعملها»).

Hyperbole is exempt by a closed list of whole idioms («ألف شكر»), matched as
the idiom and never by stem.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.brain.sourcing import is_currency, normalise

HARD = "hard"
SOFT = "soft"

_UNITS = {
    "واحد": 1, "واحده": 1,
    "اتنين": 2, "اثنين": 2, "اثنتين": 2, "اتنتين": 2, "اثنان": 2, "اثنتان": 2,
    "تلات": 3, "تلاته": 3, "ثلاث": 3, "ثلاثه": 3,
    "اربع": 4, "اربعه": 4,
    "خمس": 5, "خمسه": 5,
    "ست": 6, "سته": 6,
    "سبع": 7, "سبعه": 7,
    "تمان": 8, "تمانيه": 8, "ثمان": 8, "ثماني": 8, "ثمانيه": 8,
    "تسع": 9, "تسعه": 9,
    "عشر": 10, "عشره": 10,
}
_TEENS = {
    "حداشر": 11, "احداشر": 11, "اتناشر": 12, "اثناشر": 12,
    "تلتاشر": 13, "تلاتاشر": 13, "ثلاثتاشر": 13,
    "اربعتاشر": 14, "خمستاشر": 15, "ستاشر": 16, "سبعتاشر": 17,
    "تمنتاشر": 18, "تمانتاشر": 18, "ثمانتاشر": 18, "تسعتاشر": 19,
    # the joined spellings of the spaced «احد عشر» and «اثنا عشر»
    "احدعشر": 11, "احدىعشر": 11, "اثناعشر": 12, "اتناعشر": 12, "اثنيعشر": 12,
}
# The first half of a spaced eleven or twelve. Alone it is not a number
# («احد الطلاب» is "one of the students"); it counts only with «عشر» after it.
_TEEN_HEADS = {"احد": 1, "احدي": 1, "اثنا": 2, "اثني": 2, "اتنا": 2, "اتني": 2}
_TENS = {
    "عشرين": 20, "عشرون": 20,
    "تلاتين": 30, "ثلاثين": 30, "ثلاثون": 30,
    "اربعين": 40, "اربعون": 40,
    "خمسين": 50, "خمسون": 50,
    "ستين": 60, "ستون": 60,
    "سبعين": 70, "سبعون": 70,
    "تمانين": 80, "ثمانين": 80, "ثمانون": 80,
    "تسعين": 90, "تسعون": 90,
}
_HUNDRED = {"ميه", "مايه", "ميت", "مايت"}
_TWO_HUNDRED = {"ميتين", "مايتين"}
_HUNDRED_STEM = re.compile(
    r"^(?P<d>تلت|تلات|ثلاث|اربع|ربع|خمس|ست|سبع|تمن|تمان|ثمان|تسع)(?:ميه|مايه|ميت|مايت)$"
)
_STEM_VALUE = {
    "تلت": 3, "تلات": 3, "ثلاث": 3, "اربع": 4, "ربع": 4, "خمس": 5, "ست": 6,
    "سبع": 7, "تمن": 8, "تمان": 8, "ثمان": 8, "تسع": 9,
}
_MULTIPLIERS = {
    "الف": 10**3, "الاف": 10**3, "تلاف": 10**3,
    "مليون": 10**6, "ملايين": 10**6,
    "مليار": 10**9, "مليارات": 10**9, "ملايير": 10**9, "بليون": 10**9,
    "تريليون": 10**12, "تريليونات": 10**12,
}
_DUAL_MULTIPLIERS = {"الفين": 2 * 10**3, "مليونين": 2 * 10**6, "ملياران": 2 * 10**9}
_FRACTIONS = {
    "نص": (1, 2), "نصف": (1, 2), "ربع": (1, 4), "تلت": (1, 3), "ثلث": (1, 3),
    "تلتين": (2, 3), "ثلثين": (2, 3),
}

# Whole idioms where the number word is not a count. Matched as the phrase.
HYPERBOLE = (
    "الف شكر", "الف مليون شكر", "مليون شكر", "الف مبروك", "مليون مبروك",
    "الف سلامه", "الف رحمه", "الف تحيه", "الف عافيه", "الف هنا",
    "الف حمد لله", "الف مره", "مليون مره", "ميه في الميه", "ميه ميه",
    "الف سلام", "الف نور", "مليون تحيه", "الف الف",
)

_PRICE_NOUNS = {
    "جنيه", "جنيها", "جنيهات", "دولار", "دولارات", "ريال", "ريالات", "درهم",
    "دراهم", "يورو", "دينار", "دنانير", "قرش", "قروش", "ليره", "فلوس", "بالجنيه",
    "بالدولار", "سعر", "سعره", "سعرها", "اسعار", "تمن", "ثمن", "تكلفه", "بسعر",
    "رسوم", "مصاريف", "مرتب", "راتب", "ماهيه", "اجر", "بفلوس",
}
# A sentence about a plan or a price makes every figure in it a price, with or
# without a currency word or a counted noun: «الباقة فيها مية وعشرين» is a
# claim about the plan whether or not «قناة» is written after it.
_PLAN_NOUNS = {
    "اشتراك", "الاشتراك", "اشتراكات", "باقه", "الباقه", "باقات", "خطه", "الخطه",
    "عرض", "العرض", "تذكره", "التذكره", "سعر", "السعر", "الاسعار", "اسعار",
    "تكلفه", "التكلفه", "رسوم", "الرسوم", "بيتكلف", "بتكلف", "يكلف", "بيكلف",
}
# What a plan or a device is sold on: a figure beside these is a feature of the
# offer. Deliberately short: «مرة» and «اسئله» are not here, so «عندي تلات
# اسئلة» is background.
_OFFER_NOUNS = {
    "قناه", "قنوات", "القنوات", "جيجا", "جيجابايت", "ميجا", "ميجابايت", "تيرا",
    "جهاز", "اجهزه", "الاجهزه", "شاشه", "شاشات", "مستخدمين", "بروفايل",
}
_PERCENT_WORDS = {"نسبه", "النسبه", "بالميه", "فالميه", "بالمئه", "فالمئه", "%", "٪"}
_CALENDARS = {"ميلادي", "هجري", "قمري"}
_DATE_NOUNS = {
    "سنه", "عام", "يناير", "فبراير", "مارس", "ابريل", "مايو", "يونيو",
    "يوليو", "اغسطس", "سبتمبر", "اكتوبر", "نوفمبر", "ديسمبر", "كانون", "تموز",
    "ميلادي", "هجري", "بتاريخ", "تاريخ",
}
# A deadline is a time unit with a marker in front of it, or a due-date word in
# the sentence: a student plans around it.
_TIME_UNITS = {
    "يوم", "ايام", "يومين", "اسبوع", "اسابيع", "اسبوعين", "شهر", "شهور", "شهرين",
    "ساعه", "ساعات", "ساعتين", "دقيقه", "دقايق", "دقائق", "دقيقتين", "ثانيه",
}
_DEADLINE_MARKERS = {"بعد", "خلال", "قبل", "لحد", "حتي", "كمان", "الساعه", "ساعه"}
_DEADLINE_NOUNS = {"موعد", "ميعاد", "امتحان", "الامتحان", "تسليم", "ديدلاين", "معاد"}
_GRADE_NOUNS = {
    "درجه", "الدرجه", "درجات", "الدرجات", "تقدير", "معدل", "مجموع", "المجموع",
    "علامه", "علامات", "نجاح", "رسوب",
}
# A page, lesson or unit reference: the student opens the wrong one.
_REFERENCE_NOUNS = {
    "صفحه", "الصفحه", "صفحات", "ص", "درس", "الدرس", "فصل", "الفصل", "وحده",
    "الوحده", "باب", "الباب", "سؤال", "السؤال", "تمرين", "التمرين", "مسئله",
    "جزء", "الجزء", "محاضره", "المحاضره", "ملزمه", "ورقه",
}

_TOKEN = re.compile(r"[0-9a-z\u0621-\u064A%٪]+")


# Pairs that compose with no «و» between them: «تلات مية», «مية ألف», «نص مليون».
_ADJACENT = {
    ("unit", "hundred"), ("unit", "multiplier"), ("teen", "multiplier"),
    ("tens", "multiplier"), ("hundred", "multiplier"), ("hundred2", "multiplier"),
    ("stem", "multiplier"), ("fraction", "multiplier"), ("multiplier", "multiplier"),
    ("head", "unit"),
}


@dataclass(frozen=True)
class Figure:
    value: int
    phrase: str
    start: int
    end: int
    tier: str
    reason: str


def _kind(word: str):
    """(kind, value) for one token, or None. Kinds: unit teen tens hundred
    stem multiplier dual fraction conj."""
    if word in _TEENS:
        return ("teen", _TEENS[word])
    if word in _TENS:
        return ("tens", _TENS[word])
    if word in _TWO_HUNDRED:
        return ("hundred2", 200)
    if word in _HUNDRED:
        return ("hundred", 100)
    match = _HUNDRED_STEM.match(word)
    if match:
        return ("stem", _STEM_VALUE[match.group("d")] * 100)
    if word in _DUAL_MULTIPLIERS:
        return ("dual", _DUAL_MULTIPLIERS[word])
    if word in _MULTIPLIERS:
        return ("multiplier", _MULTIPLIERS[word])
    if word in _FRACTIONS:
        return ("fraction", _FRACTIONS[word])
    if word in _UNITS:
        return ("unit", _UNITS[word])
    if word in _TEEN_HEADS:
        return ("head", _TEEN_HEADS[word])
    return None


def _read(word: str):
    """A token with its clitic «و»/«ب»/«ل»/«ف» peeled when the rest is a number
    word. Returns (joined, kind, value) or None. «واحد» is tried whole first."""
    found = _kind(word)
    if found:
        return (False, *found)
    for prefix in ("و", "ب", "ل", "ف", "وب", "ول"):
        if word.startswith(prefix) and len(word) > len(prefix):
            found = _kind(word[len(prefix):])
            if found:
                return (prefix.startswith("و"), *found)
    return None


def _compose(items: list[tuple[bool, str, object]]) -> tuple[int, bool]:
    """The value of one run, and whether it is a real figure."""
    total = 0
    cur = 0
    last_unit = 0
    last_mult = 0
    pending = None  # a fraction waiting for the multiplier after it
    real = False
    for joined, kind, value in items:
        if kind == "head":
            continue  # «احد» without «عشر» is not a number
        if kind in ("unit", "teen", "tens"):
            cur += value
            last_unit = value if kind == "unit" and value < 10 else 0
            real = True
        elif kind in ("hundred", "hundred2", "stem"):
            if kind == "hundred" and last_unit and not joined and cur == last_unit:
                cur = cur * 100  # «تلات مية»
            else:
                cur += value
            last_unit = 0
            real = True
        elif kind == "dual":
            total += value
            cur = 0
            last_mult = value
            real = True
        elif kind == "multiplier":
            if pending is not None:
                total += value * pending[0] // pending[1]
                pending = None
            elif cur == 0 and total and value > last_mult:
                total *= value
            else:
                total += (cur or 1) * value
            cur = 0
            last_unit = 0
            last_mult = value
            real = True
        elif kind == "fraction":
            if total or cur:
                # «مليون ونص»: half of the last multiplier; against a bare
                # number the fraction is under one and rounds away.
                total += value[0] * last_mult // value[1] if last_mult else 0
                real = True
            else:
                pending = value
    return total + cur, real


def _tokens(text: str):
    return [(m.group(0), m.start(), m.end()) for m in _TOKEN.finditer(text)]


# A closed idiom that reads as a figure but is not one. Matched as a whole
# phrase in the words around the number, and consulted before any tier, so a
# word like «صفحة» sitting beside it cannot make it a page reference.
_IDIOMS_WHOLE = {"الحسنه بعشره", "الحسنه بعشر", "الف شكر", "الف سلامه"}


def _whole_idiom(words: list[str], i: int, j: int) -> bool:
    """Is the number part of a closed idiom that is not a figure at all?"""
    span = words[max(0, i - 3): min(len(words), j + 2)]
    windows = [
        " " + " ".join(span) + " ",
        " " + " ".join(w[1:] if w.startswith("و") and len(w) > 2 else w for w in span) + " ",
    ]
    return any(f" {idiom} " in window for window in windows for idiom in _IDIOMS_WHOLE)


def _idiom_at(words: list[str], i: int, j: int) -> bool:
    """Does the run words[i:j] plus the next word make a whole idiom?"""
    for k in range(j, min(j + 2, len(words)) + 1):
        if " ".join(words[i:k]) in HYPERBOLE:
            return True
    return False


def _is_reference(word: str) -> bool:
    """A reference noun, with one joining prefix allowed («ومسألة», «بالصفحة»).

    «رقم» on its own is not one: «ورقم اثنين حلو قوي» is a man listing things.
    It counts only in front of digits, or in front of a real reference noun
    («رقم الصفحة عشرين»), and both shapes are read where the number sits.
    """
    if word in _REFERENCE_NOUNS:
        return True
    for prefix in ("و", "ب", "ل", "ف", "وال", "بال", "لل"):
        if word.startswith(prefix) and word[len(prefix):] in _REFERENCE_NOUNS | {"مساله", "مسأله"}:
            return True
    return word in {"مساله", "مسأله"}


def _reference_near(words: list[str], i: int, j: int) -> bool:
    if j < len(words) and _is_reference(words[j]):
        return True
    if j < len(words) and words[j] in _TIME_UNITS:
        return False  # «خمس دقايق» is a length of time, not a page
    for k in range(i - 1, max(-1, i - 4), -1):
        if _is_reference(words[k]):
            return True
        if _read(words[k]) is not None and words[k] != "و":
            return False  # another figure sits between
    return False


def _tier(words: list[str], i: int, j: int, value: int) -> tuple[str, str]:
    """Hard when the student could act on it and be hurt; soft otherwise."""
    before = words[max(0, i - 3): i]
    after = words[j: j + 2]
    nearby = words[max(0, i - 2): i] + after
    if any(w in _PERCENT_WORDS for w in nearby):
        return HARD, "percent"
    # A currency is money in every number it is written: «جنيه», «جنيهين»,
    # «جنيهات». The price noun list alone left the dual and most of the
    # plurals soft, and a soft figure never becomes a price.
    if any(w in _PRICE_NOUNS or is_currency(w) for w in before[-1:] + after):
        return HARD, "price"
    if any(w in _PLAN_NOUNS for w in words):
        return HARD, "plan"
    if any(w in _OFFER_NOUNS for w in after[:1] + before[-1:]):
        return HARD, "offer"
    # A date word near the number makes it a date, except a calendar name on
    # its own: «تقويم هجري ماشي ثمانية» is a man choosing a calendar, not a
    # date. A calendar name needs the figure to be a year, or a date unit
    # after it.
    # A calendar name right before the number is a date: «عقد القران هجري
    # خمسة عشر», «الفرح هجري خمسة عشر». With a word between them («تقويم
    # هجري ماشي ثمانية») it is talk about a calendar, not a date.
    if (before and before[-1] in _CALENDARS) or (after and after[0] in _CALENDARS):
        return HARD, "date"
    # A day or month named before the number is a date a student could act
    # on: «الاجازة يوم ثمانية», «هسلم يوم ثمانية», «الاجازة شهر ثمانية».
    # A unit after the number is a length of time, not a date: «اقرا صفحة
    # واسمعه، خمس دقايق وخلاص» is study advice, and it stays soft unless a
    # deadline word is in the sentence (the rule below).
    if before and before[-1] in _TIME_UNITS:
        # Only the day-of-month or month sense: «يوم ثمانية» is the eighth,
        # while «في يوم مية مرة» is a count of repetitions, not a date.
        unit = before[-1]
        if (unit == "يوم" and 1 <= value <= 31) or (unit in {"شهر", "شهرين"} and 1 <= value <= 12):
            return HARD, "date"
    date_words = [w for w in nearby if w in _DATE_NOUNS]
    if date_words:
        calendar_only = all(w in _CALENDARS for w in date_words)
        unit_beside = (after and after[0] in _TIME_UNITS) or (before and before[-1] in _TIME_UNITS)
        due = any(w in _DEADLINE_NOUNS for w in words)
        if not calendar_only or 1900 <= value <= 2100 or unit_beside or due:
            return HARD, "date"
    if after and after[0] in _TIME_UNITS and (
        any(w in _DEADLINE_MARKERS for w in before) or any(w in _DEADLINE_NOUNS for w in words)
    ):
        return HARD, "deadline"
    if before and before[-1] in {"الساعه", "ساعه"}:
        return HARD, "time"
    # A grade or a page reference is read where the number sits, not anywhere
    # in the sentence: «اقرا صفحة واسمعه خمس دقايق» is a study habit, and only
    # «الصفحة عشرين» or «عشرين صفحة» is a reference.
    close = before[-3:] + after[:2]
    if any(w in _GRADE_NOUNS for w in close):
        return HARD, "grade"
    # A reference noun up to three words before the number, with no other
    # figure between them («صفحة في الكتاب عشرين»), or right after it.
    if _reference_near(words, i, j):
        return HARD, "reference"
    # A year only when no counted noun follows: «قرأت ألفين صفحة» is a page
    # count, «في ألفين وخمسة وعشرين» is a year.
    if 1900 <= value <= 2100 and (not after or after[0] in {"م", "ميلادي", "هجري", "و", "في", "من", "الي"}):
        return HARD, "year"
    return SOFT, "bare"


def figures(text: str | None) -> list[Figure]:
    """Every figure written in number words, with its tier."""
    body = normalise(text)
    toks = _tokens(body)
    words = [t[0] for t in toks]
    out: list[Figure] = []
    i = 0
    n = len(words)
    while i < n:
        first = _read(words[i])
        if first is None:
            i += 1
            continue
        run: list[tuple[bool, str, object]] = []
        j = i
        while j < n:
            word = words[j]
            if word == "و" and j + 1 < n and _read(words[j + 1]):
                j += 1
                continue
            read = _read(word) if j == i else _read(word)
            if read is None:
                break
            joined, kind, value = read
            # «عشر» after a unit is a teen: «تلات عشر» is not 13 in speech, but
            # «ثلاثة عشر» is. Only the unit+عشر shape with no «و» is a teen.
            if kind == "unit" and value == 10 and run and run[-1][1] == "head" and not joined:
                run[-1] = (run[-1][0], "teen", run[-1][2] + 10)
                j += 1
                continue
            if kind == "unit" and value == 10 and run and run[-1][1] == "unit" and not joined and run[-1][2] < 10:
                run[-1] = (run[-1][0], "teen", run[-1][2] + 10)
                j += 1
                continue
            glued = joined or (j > i and words[j - 1] == "و")
            if run and not glued and (run[-1][1], kind) not in _ADJACENT:
                break  # a new number, not a continuation: «مليون واحد»
            run.append((glued, kind, value))
            j += 1
        value, real = _compose(run)
        phrase_words = words[i:j]
        phrase = " ".join(phrase_words)
        i_end = j
        start = toks[i][1]
        if real and i > 0 and words[i - 1].isdigit():
            # A digit then a word: «10 آلاف» is 10000 and «3 مية» is 300, one
            # figure. A digit then a «و» fragment («120 وعشرين») is not a new
            # figure, the digits are the figure and the digit rule reads them.
            if run and run[0][1] in ("multiplier", "hundred", "stem") and not run[0][0]:
                value *= int(words[i - 1])
                phrase = words[i - 1] + " " + phrase
                start = toks[i - 1][1]
            else:
                # «الباقة فيها 120 وعشرين»: the fragment restates the digits,
                # so the figure is the digits. Dropping it would leave the
                # number out of the report entirely.
                phrase = words[i - 1] + " " + phrase
                start = toks[i - 1][1]
                value = int(words[i - 1])
        if real and _whole_idiom(words, i, j):
            i = max(j, i + 1)
            continue
        if real and not _idiom_at(words, i, j) and not _ordinary_single(run, phrase_words, words, j):
            tier, reason = _tier(words, i, j, value)
            out.append(Figure(value, phrase, start, toks[i_end - 1][2], tier, reason))
        i = max(j, i + 1)
    return out


def _ordinary_single(run, phrase_words, words, j) -> bool:
    """«واحد صاحبي», «ست البيت»: a lone token that is mostly an ordinary word."""
    if len(run) != 1:
        return False
    token = phrase_words[0]
    if token.lstrip("وبلف") in {"واحد", "واحده"} or token in {"واحد", "واحده", "ست", "عشر"}:
        return True
    return False


def values(text: str | None) -> set[int]:
    return {f.value for f in figures(text)}
