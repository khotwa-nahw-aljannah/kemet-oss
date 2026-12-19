"""Which search sentence actually answers the question.

The defect this module fixes: he asked the Egypt price of YouTube Premium and
got "7.99 دولار". The number was real, it was in the search results, and the
guard let it through because it only asked "does this number exist somewhere
in what we were given?". A US price answered a question about Egypt, and the
guard laundered it.

So a sentence only counts as a source when it answers *this* question, which
needs three conditions, all of them required:

  1. product  - the sentence (or the page title it sits under) names something
                the question names. No product match, no source.
  2. locale   - when the question has a locale (it names one, or it asks for a
                price, which always has one), the sentence has to carry a
                marker of that locale: مصر, جنيه or EGP for an Egypt question.
                A foreign currency alone never passes.
  3. period   - when the question names a period (شهري, سنوي), the sentence has
                to name the same one, so a yearly figure cannot answer a
                monthly question.

Anything that fails is dropped, and a number whose only support was dropped is
unbacked, so the honest line fires instead of the number.

Conservative on purpose: a sentence we cannot verify is not a source. A wrong
number is worse than "مش متأكد".

This module also owns what the reply may say about its sources: it names the
domain the accepted sentence came from, it drops a sentence that names a
different source, and it drops non-sequiturs like "اسأل دار الإفتاء" in answer
to a subscription price.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence
from urllib.parse import urlparse

# ---------------------------------------------------------------------------
# Text normalisation
# ---------------------------------------------------------------------------

_ARABIC_DIACRITICS = re.compile(r"[\u0617-\u061A\u064B-\u0652\u0670\u0640]")
_ARABIC_FOLD = str.maketrans(
    {"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ؤ": "و", "ئ": "ي"}
)
_TOKEN = re.compile(r"[0-9a-z\u0621-\u064A]+")


def normalise(text: str | None) -> str:
    """Lower case, no diacritics, one spelling of alef/ya/ta-marbuta."""
    body = _ARABIC_DIACRITICS.sub("", text or "")
    body = body.translate(_ARABIC_FOLD).lower()
    return re.sub(r"\s+", " ", body).strip()


def match_normalise(text: str | None) -> str:
    """The fold used for matching only: normalise, then write ؤ and ئ as ي.

    «مسؤول» and «مسئول» are the same word written two ways, and the plain fold
    turns them into مسوول and مسيول. Writing both seated hamzas as ي first makes
    them equal, and it keeps «فائدة» on «فايده», which is how the money markers
    are spelled. Nothing here changes the text anyone reads; it only decides
    what compares equal.
    """
    body = (text or "").replace("\u0624", "\u064a").replace("\u0626", "\u064a")
    return normalise(body)


def _bare(token: str) -> str:
    """Drop the Arabic article, so الاشتراك and اشتراك compare equal."""
    return token[2:] if len(token) > 4 and token.startswith("ال") else token


def tokens(text: str | None) -> list[str]:
    return [_bare(token) for token in _TOKEN.findall(normalise(text))]


def has_marker(text: str | None, marker: str) -> bool:
    """True when the marker is there as a word, not inside another one.

    "يوم" sits inside "بريميوم", and reading that as a day made a monthly
    price look like a daily one.
    """
    # The Arabic article rides on the word: العائلي is عائلي with ال in
    # front, and a plain boundary check would miss it.
    pattern = r"(?<!\w)(?:ال)?" + re.escape(normalise(marker)) + r"(?!\w)"
    return re.search(pattern, normalise(text)) is not None


def has_digit(text: str | None) -> bool:
    return bool(re.search(r"[0-9\u0660-\u0669]", text or ""))


# A price is a number next to money. "خصم 30%" and "2025" are numbers in a
# price page, not the price, so a price question needs one of these.
# He writes money in the plural as often as the singular: «مية وعشرين جنيهات»
# is 120 EGP, and «مية وعشرين جنيهين» is the same 120. One spelling of every
# currency, so every reader matches the same forms.
_CURRENCY_SINGULARS = {
    "جنيهات": "جنيه", "جنيهين": "جنيه", "جنيهان": "جنيه",
    "قروش": "قرش", "قرشين": "قرش", "قرشان": "قرش",
    "دولارات": "دولار", "دولارين": "دولار", "دولاران": "دولار",
    "ريالات": "ريال", "ريالين": "ريال", "ريالان": "ريال",
    "درهمات": "درهم", "درهمين": "درهم", "درهمان": "درهم",
    "يوروات": "يورو", "يوروين": "يورو", "يوروان": "يورو",
    "دينارات": "دينار", "دينارين": "دينار", "ديناران": "دينار",
    "ليرات": "ليره", "ليرتين": "ليره", "ليرتان": "ليره",
}

_CURRENCY = (
    "جنيه", "ج.م", "ج م", "قرش", "دولار", "ريال", "درهم", "يورو", "دينار",
    "ليره",
    "egp", "usd", "sar", "aed", "eur", "gbp", "£", "\$", "€",
)
# Every form in the match, longest first, so «جنيهات» is read whole and not as
# «جنيه» with two letters left over.
_CURRENCY_ALTERNATION = "|".join(
    sorted({*_CURRENCY, *_CURRENCY_SINGULARS}, key=len, reverse=True)
)
_PRICE_AFTER = re.compile(
    r"([0-9\u0660-\u0669]+(?:[.,٫][0-9\u0660-\u0669]+)*)\s*(?:" + _CURRENCY_ALTERNATION + r")",
    re.I,
)
_PRICE_BEFORE = re.compile(
    r"(?:" + _CURRENCY_ALTERNATION + r")\s*([0-9\u0660-\u0669]+(?:[.,٫][0-9\u0660-\u0669]+)*)",
    re.I,
)


TIER_MARKERS = {
    "individual": ("individual", "فردي", "فرديه", "شخصي"),
    "family": ("family", "عائلي", "عائليه", "العائله"),
    "student": ("student", "طالب", "طلبه", "طلاب"),
    "duo": ("duo",),
    "lite": ("lite", "لايت"),
}


def tier_of(text: str | None) -> str | None:
    """Which plan a sentence is about, or None for the plain one.

    "بكام اشتراك يوتيوب بريميوم" asks about the plain plan, so a Family or
    Student price is a different price, not a disagreement.
    """
    for tier, markers in TIER_MARKERS.items():
        if any(has_marker(text, marker) for marker in markers):
            return tier
    return None


def currency_of(text: str | None) -> str:
    """The currency marker attached to the figure, normalised."""
    body = normalise(text)
    for match in re.finditer(
        r"([0-9\u0660-\u0669]+(?:[.,٫][0-9\u0660-\u0669]+)*)\s*("
        + _CURRENCY_ALTERNATION
        + r")",
        body,
        re.I,
    ):
        return _currency_singular(match.group(2))
    for match in re.finditer(
        r"(" + _CURRENCY_ALTERNATION + r")\s*([0-9\u0660-\u0669]+)",
        body,
        re.I,
    ):
        return _currency_singular(match.group(1))
    return ""


LOCAL_CURRENCIES = {"eg": ("جنيه", "ج.م", "ج م", "egp")}


def currencies_of(text: str | None) -> set[str]:
    """Every currency marker in the sentence, not only the first one.

    currency_of answers "which money is this figure in", which is the first
    marker by design. A sentence can state a price in dollars and the same
    price in pounds - "الاشتراك 13.99 دولار (250 جنيه)" - and asking whether
    it states the local currency has to see the pounds wherever they sit.
    """
    body = normalise(text)
    found: set[str] = set()
    for match in re.finditer(
        r"([0-9\u0660-\u0669]+(?:[.,٫][0-9\u0660-\u0669]+)*)\s*("
        + _CURRENCY_ALTERNATION
        + r")",
        body,
        re.I,
    ):
        found.add(_currency_singular(match.group(2).strip().lower()))
    for match in re.finditer(
        r"(" + _CURRENCY_ALTERNATION + r")\s*([0-9\u0660-\u0669]+)",
        body,
        re.I,
    ):
        found.add(_currency_singular(match.group(1).strip().lower()))
    # A price written in words names its currency in words too: «مية وعشرين
    # جنيه» states the pound with no digit in front of it.
    for _value, unit in word_money_pairs(text):
        if is_currency(unit):
            found.add(unit)
    return found


def is_local_currency(locale: str | None, text: str | None) -> bool:
    wanted = LOCAL_CURRENCIES.get(locale or "eg", ())
    return bool(currencies_of(text) & set(wanted))


def local_price(text: str | None) -> str:
    """The figure the sentence states in the local currency, if it states one.

    "13.99 دولار (250 جنيه)" states the same price twice. Which one is read
    must not depend on which came first, so the local figure wins whenever
    the sentence has one.
    """
    wanted = set(LOCAL_CURRENCIES.get("eg", ()))
    for figure, unit in figures_of(text):
        if unit and unit in wanted:
            return figure
    return ""


def monthly_amount(text: str | None) -> float | None:
    """The figure as a monthly amount, for comparison only."""
    price = local_price(text) or primary_price(text)
    if not price:
        return None
    try:
        value = float(price.replace("٫", "."))
    except ValueError:
        return None
    if _period_named(text) == "year":
        return value / 12
    return value


def primary_price(text: str | None) -> str:
    """The figure the sentence leads with, which is its own price.

    "EGP 114.99/mo ($2.13)" states one price and converts it: the first
    figure is the price, the second is the same money in dollars.
    """
    body = normalise(text)
    best: tuple[int, str] | None = None
    for pattern in (_PRICE_AFTER, _PRICE_BEFORE):
        for match in pattern.finditer(body):
            value = match.group(1).replace(",", "").replace("٫", ".")
            if best is None or match.start(1) < best[0]:
                best = (match.start(1), value)
    return best[1] if best else ""


def price_numbers(text: str | None) -> set[str]:
    """The figures in the sentence that are attached to a currency."""
    found: set[str] = set()
    body = normalise(text)
    for pattern in (_PRICE_AFTER, _PRICE_BEFORE):
        for match in pattern.finditer(body):
            found.add(match.group(1).replace(",", "").replace("٫", "."))
    for value, unit in word_money_pairs(text):
        if is_currency(unit):
            found.add(value)
    return found


# ---------------------------------------------------------------------------
# Figures that are not money
# ---------------------------------------------------------------------------

_DIGITS = re.compile(r"[0-9\u0660-\u0669][0-9\u0660-\u0669.,\u066c\u066b]*")
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# The units a figure is stated in, when the sentence names one. Money is
# handled by the price rule; this is for the rest: dates, counts, durations.
_UNIT_WORDS = frozenset(
    {
        "%",
        "٪",
        "بالمية",
        "بالميه",
        "يوم",
        "ايام",
        "أيام",
        "شهر",
        "شهور",
        "سنه",
        "سنة",
        "سنين",
        "اسبوع",
        "أسبوع",
        "ساعه",
        "ساعة",
        "ساعات",
        "دقيقه",
        "دقيقة",
        "دقايق",
        "كيلو",
        "كيلومتر",
        "متر",
        "مليون",
        "الف",
        "ألف",
    }
)


def _currency_singular(unit: str) -> str:
    """One spelling of a currency, so a plural price is read as money."""
    return _CURRENCY_SINGULARS.get(unit, unit)


def is_currency(word: str) -> bool:
    """Is this word a currency, in whatever number it is written?

    The one test every reader uses: a currency is money in the singular, the
    dual and the plural alike, so «جنيه», «جنيهين» and «جنيهات» are one thing.
    """
    return _currency_singular(word) in _CURRENCY_UNITS


def _normalise_figure(raw: str) -> str:
    """One spelling of a number: no separators, no trailing zeros."""
    value = raw.translate(_ARABIC_DIGITS)
    value = value.replace(",", "").replace("٬", "").replace("٫", ".")
    if "." in value:
        whole, _, fraction = value.partition(".")
        fraction = fraction.rstrip("0")
        value = f"{whole}.{fraction}" if fraction else whole
    return value.rstrip(".")


def word_counts(text: str | None) -> set[tuple[str, str]]:
    """Counts written in words, as (value, unit) pairs like the digit form.

    «مية وعشرين قناة» is 120 قناة. Only a number word followed by a noun that
    is neither money nor a period counts, so ordinary speech is not read as a
    figure. The values come from the same table the reply check uses.
    """
    from app.brain import grounding  # local: the two would cycle

    table = {normalise(word): value for word, value in grounding.NUMBER_WORDS.items()}
    keys = sorted((re.escape(key) for key in table), key=len, reverse=True)
    one = "(?:" + "|".join(keys) + ")"
    pattern = re.compile(
        r"(?<!\w)(?P<num>" + one + r"(?:\s+و?" + one + r")*)\s+(?P<unit>[^\s\d.,،؛]{2,12})"
    )
    out: set[tuple[str, str]] = set()
    for match in pattern.finditer(normalise(text)):
        unit = _currency_singular(match.group("unit"))
        # The counted thing is a noun: not money, not a period, not the next
        # number of the chain, and not a word that only joins. The same rule
        # reads the digit form, and a currency in the plural is money here too.
        if not _is_counted_thing(unit):
            continue
        total = 0
        for word in re.split(r"\s+", match.group("num")):
            word = word[1:] if word.startswith("و") and word not in table else word
            total += table.get(word, 0)
        if total:
            out.add((str(total), unit))
    out.update(_dual_counts(table, normalise(text)))
    return out


_DUAL = re.compile(r"(?<![\w])(?P<stem>[^\s\d.,،؛]{2,12}?)تين(?![\w])")


def _noun_stem(stem: str) -> bool:
    """Does the part before «تين» look like a feminine noun's stem?

    «قنا|تين», «كلم|تين», «مشكل|تين» do. «بي|تين», «وق|تين» are too short to be
    one, and a three-letter stem that opens with «م» is the participle shape
    of «ملف|تين» (مُلفِتين, "eye-catching"), whose ت is a root letter.
    """
    return len(stem) >= 3 and not (len(stem) == 3 and stem.startswith("م"))


def _dual_counts(table: dict[str, int], body: str) -> set[tuple[str, str]]:
    """A thing counted by its feminine dual: «قناتين» is 2 قناة, as «2 قناة» is.

    The dual is how Arabic says two, so it is a figure like any number word.
    It reads as a counted thing by the same rule as every other count: money
    and filler words are not, and neither are the number words that happen to
    end the same way («ستين», «ميتين»). A period is not excluded: «ساعتين» is
    2 ساعة, exactly as «2 ساعة» is; «سنتين» stays out only because «سنة» is a
    period unit.

    The stem has to look like a noun (see _noun_stem). A word that only ends
    in «تين» because the ت belongs to it, an adjective plural like «ملفتين»
    or a masculine dual like «بيتين», is not read as a count.

    Declared limit: the masculine dual («جهازين», «مستخدمين») ends like an
    ordinary plural, so it is not read at all. «2 جهاز» counts and «جهازين»
    does not, on purpose: reading a plural as a dual is the worse mistake.
    """
    out: set[tuple[str, str]] = set()
    for match in _DUAL.finditer(body):
        word = match.group(0)
        # «ستين», «بميتين» (with a one-letter prefix) are number words.
        if word in table or _bare(word) in table or word[1:] in table:
            continue
        stem = match.group("stem")
        if stem.startswith("ال"):
            stem = stem[2:]
        unit = stem + "ه"
        if _noun_stem(stem) and _is_counted_thing(unit) and _bare(word) not in FILLER_WORDS:
            out.add(("2", unit))
    return out


def carries_a_word_figure(text: str | None) -> bool:
    """True when a sentence states a figure in words that a reader can act on.

    The unit-adjacent reader alone said «الاشتراك مية وعشرين في الشهر» carries
    no figure at all, because no number word sits beside a unit noun, so a
    source that states the price was thrown away before it could answer. The
    grammar reader reads the whole phrase and only counts the HARD tier, and
    the dual reader stays beside it because «قناتين» is one figure the grammar
    reader does not read.
    """
    from app.brain import grounding  # local: the two would cycle

    return bool(grounding.word_numbers_in(text)) or bool(dual_counts(text))


def dual_counts(text: str | None) -> set[tuple[str, str]]:
    """Only the dual reader of word_counts: «قناتين» is 2 قناة.

    The plain-answer gate reads number words with number_words.figures and
    keeps this one beside it, because a dual is one figure the grammar reader
    does not read.
    """
    from app.brain import grounding  # local: the two would cycle

    table = {normalise(word): value for word, value in grounding.NUMBER_WORDS.items()}
    return _dual_counts(table, normalise(text))


_UNIT_FILLERS = {"من", "في", "على", "كل", "عشان", "لمده", "لمدة"}


def _unit_after(folded: str, pos: int) -> str:
    """The word the figure is stated in, read from the text after it."""
    tail = folded[pos:].lstrip()
    word = re.match(r"[^\s\d]{1,12}", tail)
    unit = word.group(0).strip(".:،,؛;()[]«»\"'") if word else ""
    if unit in _UNIT_FILLERS:
        rest = tail[tail.find(unit) + len(unit) :].lstrip()
        following = re.match(r"[^\s\d]{1,12}", rest)
        unit = following.group(0).strip(".:،,؛;()[]«»\"'") if following else ""
    return unit.lower()


def word_money_pairs(text: str | None) -> set[tuple[str, str]]:
    """Money written in words, as (value, unit) pairs like the digit form.

    «مية وخمسين جنيه» is 150 جنيه, and the plain word count cannot read it
    because it excludes money units on purpose. Only a HARD-tier figure with
    a word after it becomes a pair, so a SOFT «في تلات حاجات» adds nothing.
    """
    from app.brain import number_words  # local: number_words imports sourcing

    folded = match_normalise(text)
    out: set[tuple[str, str]] = set()
    for figure in number_words.figures(text):
        if figure.tier != number_words.HARD:
            continue
        phrase = match_normalise(figure.phrase)
        start = folded.find(phrase)
        if start < 0:
            continue
        unit = _currency_singular(_unit_after(folded, start + len(phrase)))
        if unit:
            out.add((_normalise_figure(str(figure.value)), unit))
    return out


def figures_of(text: str | None) -> frozenset[tuple[str, str]]:
    """Every number in the sentence with the unit it is stated in.

    A date, a count, a duration and a percentage are all figures, and none of
    them is money. Comparing amounts cannot see them: two pages stating the
    same date agree here even though neither states a price.
    """
    body = normalise(text)
    found: set[tuple[str, str]] = set()
    for match in _DIGITS.finditer(body):
        tail = body[match.end() : match.end() + 14].lstrip()
        if tail[:1] in {"%", "٪"}:
            unit = "%"
        else:
            # The word that follows the number is part of the figure. Keying
            # on the number alone made "15 يونيو" and "15 يوليو" the same
            # figure, and a bare "15" agreed with any other bare "15".
            word = re.match(r"[^\s\d]{1,12}", tail)
            unit = word.group(0).strip(".:،,؛;()[]").lower() if word else ""
            # "١٥ من يونيو" and "١٥ يونيو" are the same date, and he writes
            # both. A filler between the number and the word it belongs to is
            # not part of the figure.
            if unit in {"من", "في", "on", "of"}:
                rest = tail[tail.find(unit) + len(unit) :]
                following = re.match(r"[^\s\d]{1,12}", rest.lstrip())
                unit = (
                    following.group(0).strip(".:،,؛;()[]").lower()
                    if following
                    else ""
                )
            # "٥ في المية" and "٥٪" are the same figure, and he writes both.
            if unit in {
                "الميه",
                "المايه",
                "المائه",
                "بالميه",
                "بالمائه",
                "فالميه",
                "فالمائه",
                "percent",
            }:
                unit = "%"
        found.add((_normalise_figure(match.group(0)), _currency_singular(unit)))
    found.update(word_counts(body))
    found.update(word_money_pairs(text))
    return frozenset(found)


# ---------------------------------------------------------------------------
# What the question is about
# ---------------------------------------------------------------------------

# Question words, fillers and words that say "this is a price/time question"
# rather than naming the thing being asked about.
_GENERIC = {
    "بكام", "كام", "كم", "ايه", "هو", "هي", "هل", "في", "من", "علي", "عن",
    "لو", "عايز", "عاوز", "ممكن", "قولي", "ياريت", "دلوقتي", "النهارده",
    "سعر", "اسعار", "سعره", "بسعر", "تمن", "ثمن", "price", "cost", "prices",
    # A category, not a product: "اشتراك" sits in every subscription sentence,
    # so matching on it let a Netflix price answer a YouTube question.
    "اشتراك", "اشتراكات", "subscription", "service", "خدمه",
    "how", "much", "the", "a", "an", "of", "for", "in", "is", "are", "what",
    "when", "where", "which", "costs", "does", "do", "and", "to", "it",
    "امتي", "متي", "موعد", "ميعاد", "توقيت", "ساعه", "تاريخ", "day", "time",
    "دلوقت", "حاليا", "الان", "علي", "فوق", "تحت", "ده", "دي", "دا",
    # A word for "the thing" is not the thing. «المنصة فيها كام قناة؟» names no
    # product, and a sentence that repeats the word back has named none either:
    # every page on the topic says المنصة, so matching it proves nothing.
    "منصه", "منصات", "موقع", "مواقع", "تطبيق", "تطبيقات", "ابلكيشن",
    "برنامج", "شبكه", "منتج", "خدمات",
    # An attribute is not the thing either: «40 قناة» says how many channels,
    # not which service has them.
    "قناه", "قنوات", "قناه", "باقه", "باقات",
    # The two-letter particles. They are a closed class: a question opens with
    # one of them («ما هو سعر اشتراك شاهد؟», «او شاهد بكام؟») and, left out of
    # this list, the particle became the subject of the question and Shahid's
    # own page could not match it. «وي» and «دو» are deliberately not here:
    # they are products, WE and Du, however short they look.
    "ما", "لا", "او", "يا", "كل", "اي", "ان", "قد", "بل", "ثم",
}

PERIODS: dict[str, tuple[str, ...]] = {
    "month": (
        "شهر", "شهري", "شهريا", "بالشهر", "للشهر", "الشهر", "month",
        "monthly", "per month", "/mo", "a month",
    ),
    "year": (
        "سنه", "سنوي", "سنويا", "بالسنه", "للعام", "عام", "year", "yearly",
        "annual", "annually", "per year", "/yr", "a year",
    ),
    "week": ("اسبوع", "اسبوعي", "اسبوعيا", "week", "weekly", "per week"),
    "day": ("يوم", "يومي", "يوميا", "day", "daily", "per day"),
}

# Markers that place a sentence in a locale. Egypt first because that is the
# owner's market and the default for any price question.
LOCALE_MARKERS: dict[str, tuple[str, ...]] = {
    "eg": (
        "مصر", "مصري", "جنيه", "بالجنيه", "ج.م", "egp", "القاهره", "قاهره",
        "egypt", "egyptian",
    ),
    "sa": ("السعوديه", "سعودي", "ريال", "sar", "الرياض", "saudi"),
    "ae": ("الامارات", "امارات", "درهم", "aed", "دبي", "dubai", "uae"),
    "us": ("امريكا", "الولايات المتحده", "دولار", "usd", "dollar", "usa"),
    "uk": ("بريطانيا", "استرليني", "gbp", "pound", "uk"),
    "eu": ("اوروبا", "يورو", "eur", "euro", "europe"),
}

DEFAULT_PRICE_LOCALE = "eg"

_PRICE_INTENT = ("بكام", "سعر", "اسعار", "price", "cost", "تمن")
# "كام" alone is a count as often as a price: "امتحان الثانوية يوم كام؟".
_COUNT_INTENT = ("كام", "كم", "how many")
# «كام» asks how many or how much, and only the rest of the question says
# which. With one of these words in it, it is a price question, and a price
# question about an Egyptian service must keep the Egypt default rather than
# accept a US price from a US page.
_DECIMAL = re.compile(r"[0-9\u0660-\u0669][.,\u066b][0-9]")


def is_money_sentence(sentence: str | None) -> bool:
    """Public name for the money-shaped test, shared with the claim ledger."""
    return _money_shaped(sentence)


def _money_shaped(sentence: str | None) -> bool:
    """Does this sentence state money, whatever currency word it uses?

    price_numbers only knows the currency words it was taught, so an English
    "13.99 US dollars" carried no price as far as the gate could see. A
    decimal figure is money-shaped on its own: counts and dates are whole
    numbers.
    """
    if carries_the_number_type("price", sentence):
        return True
    return bool(_DECIMAL.search(normalise(sentence)))


# Units that say "this figure is money". A figure with one of these is not a
# count or a date, so it cannot make a sentence usable on its own.
_CURRENCY_UNITS = {
    "جنيه", "ج.م", "egp", "دولار", "usd", "us", "dollar", "dollars", "$",
    "يورو", "eur", "euro", "€", "ريال", "sar", "درهم", "قرش", "aed", "gbp", "£",
    "pound", "pounds", "دينار", "kwd", "qar", "omr", "chf", "cny", "inr",
    "ليره",
}

# A figure stated "per month" is a price, not a count: "13.99 monthly"
# says money without naming a currency, and it must not pass the gate as if
# the period word made it a quantity.
_PERIOD_UNITS = {
    "شهري", "شهريه", "شهر", "سنوي", "سنويه", "سنه", "يومي", "يوم",
    "اسبوعي", "أسبوعي", "أسبوع", "اسبوع", "monthly", "month", "yearly",
    "year", "annual", "annually", "weekly", "week", "daily", "day",
    "per", "شهرين",
}

_PRICE_NOUNS = (
    "اشتراك", "اشتراكات", "سعر", "اسعار", "سعره", "تكلفة", "تكلفه", "رسوم",
    "شهري", "سنوي", "باقة", "باقه", "price", "cost", "subscription", "plan",
)


def has_price_noun(text: str | None) -> bool:
    """Does this say money or a plan - «اشتراك», «سعر», «باقة»?

    A figure on its own is a number. A figure next to one of these is a price,
    and a price sentence is the one place a brand name sits next to its figure,
    which is what lets a two-letter brand mean the brand instead of the word it
    shares its letters with.
    """
    return any(has_marker(text, noun) for noun in _PRICE_NOUNS)


_DATE_INTENT = ("امتي", "متي", "موعد", "ميعاد", "توقيت", "when", "ساعه كام")


def _intent(question: str | None) -> str | None:
    lowered = normalise(question)
    if any(word in lowered for word in _PRICE_INTENT):
        return "price"
    if any(word in lowered for word in _DATE_INTENT):
        return "date"
    if any(word in lowered for word in _COUNT_INTENT):
        if any(noun in lowered for noun in _PRICE_NOUNS):
            return "price"
        return "count"
    return None


def _locale_named(question: str | None) -> str | None:
    for locale, markers in LOCALE_MARKERS.items():
        if any(has_marker(question, marker) for marker in markers):
            return locale
    return None


def _period_named(text: str | None) -> str | None:
    for period, markers in PERIODS.items():
        if any(has_marker(text, marker) for marker in markers):
            return period
    return None


def _marker_tokens(groups: dict[str, tuple[str, ...]]) -> set[str]:
    found: set[str] = set()
    for markers in groups.values():
        for marker in markers:
            found.update(_bare(token) for token in _TOKEN.findall(normalise(marker)))
    return found


_LOCALE_TOKENS = _marker_tokens(LOCALE_MARKERS)
_PERIOD_TOKENS = _marker_tokens(PERIODS)


@dataclass(frozen=True)
class QuestionProfile:
    """What a sentence has to match to count as an answer."""

    product_tokens: tuple[str, ...]
    locale: str | None
    period: str | None
    intent: str | None
    tier: str | None = None


def _is_machinery(token: str) -> bool:
    from app.brain import followup as him_followup  # local: the two would cycle

    return him_followup.is_machinery(token)


def _product_name(token: str) -> str | None:
    """The name a spelling resolves to, when the alias table knows it."""
    from app.brain import claim_ledger  # local: the two would cycle

    name = claim_ledger.canonical_product(token)
    return name if name in claim_ledger.PRODUCT_ALIASES else None


def _names_a_product(token: str) -> bool:
    return _product_name(token) is not None


def _is_not_a_name(token: str) -> bool:
    from app.brain import claim_ledger  # local: the two would cycle

    return claim_ledger.not_a_name(token)


# Words that join or qualify rather than name a product, with the pronoun
# suffixes that ride on them: «معه», «معاها», «وكمان», «برضه». The class is
# built from stems rather than listed word by word, because every word that
# broke this was one nobody had thought to list.
_FILLER_STEMS = (
    "كمان", "كذلك", "برضو", "برضه", "بعدين", "بعدها", "مع", "معا", "ولا",
    "او", "و", "بس", "تاني", "طب", "طيب", "ايضا", "كده", "زي", "علي", "في",
    "من", "عن",
)
_PRONOUN_SUFFIXES = ("", "ه", "ها", "هم", "هما", "ك", "كم", "ي", "نا")
FILLER_WORDS = frozenset(
    _bare(stem + suffix)
    for stem in _FILLER_STEMS
    for suffix in _PRONOUN_SUFFIXES
)


def is_filler(token: str | None) -> bool:
    """A word that joins or qualifies rather than naming something."""
    key = _bare(normalise(token))
    if not key:
        return False
    if _names_a_product(key):
        # «وي» is WE whatever its shape looks like to the machinery list.
        return False
    if key in FILLER_WORDS or key in _GENERIC:
        return True
    if key.startswith("و") and (key[1:] in FILLER_WORDS or key[1:] in _GENERIC):
        return True
    return _is_machinery(key)


def product_spellings(text: str | None) -> list[tuple[str, str | None]]:
    """Every spelling in the text that may name a product, in his order.

    One normaliser for both readers of a question: `question_profile` and
    `products_asked` resolve names here, so the two paths cannot drift apart.
    Each entry is (bare, glued): `bare` is the name with any conjunction
    removed, `glued` the spelling as he wrote it when the conjunction rides on
    the name. A known name resolves to itself in either position, so «وي» and
    «ووي» are one name, and a filler never appears at all.
    """
    out: list[tuple[str, str | None]] = []
    for token in tokens(text):
        if is_filler(token):
            continue
        if _product_name(token):
            # A name the table knows is a name in the position he wrote it;
            # the caller adds the table's own spelling beside it.
            entry: tuple[str, str | None] = (token, None)
        elif token.startswith("و") and len(token) > 2:
            bare = token[1:]
            if is_filler(bare):
                continue
            if _product_name(bare):
                # The conjunction rides on a name the table knows: the bare
                # name is the name, and the glued spelling is not a spelling
                # any page writes. A known name is never ruled out as not a
                # name: «وشاهد» is Shahid even though «شاهد» is also a verb.
                entry = (bare, None)
            elif _is_not_a_name(bare):
                continue
            else:
                entry = (bare, token)
        else:
            entry = (token, None)
        if entry not in out:
            out.append(entry)
    return out


def question_profile(question: str | None) -> QuestionProfile:
    intent = _intent(question)
    locale = _locale_named(question)
    if locale is None and intent == "price":
        # A price always belongs to a market. His is Egypt.
        locale = DEFAULT_PRICE_LOCALE
    product: list[str] = []
    for bare, glued in product_spellings(question):
        for spelling in (bare, _product_name(bare) or bare):
            # A two-letter brand is a brand: «وي» is a real Egyptian product,
            # and dropping every short token made it invisible to the product
            # tests. A single letter is still noise.
            if len(spelling) < 2 or spelling.isdigit():
                continue
            if spelling in _LOCALE_TOKENS or spelling in _PERIOD_TOKENS:
                continue
            if spelling not in product:
                product.append(spelling)
        # A name the table does not know keeps the spelling he wrote beside
        # its bare form: the sentence that answers it may carry either.
        if glued and glued not in product:
            product.append(glued)
    return QuestionProfile(
        product_tokens=tuple(product),
        locale=locale,
        period=_period_named(question),
        intent=intent,
        tier=tier_of(question),
    )


# ---------------------------------------------------------------------------
# The three conditions
# ---------------------------------------------------------------------------


def _product_matches(profile: QuestionProfile, sentence: str, context: str) -> bool:
    if not profile.product_tokens:
        # The question names no product («كام قناة فيه؟»): there is no name to
        # match, and the count, period and locale tests are what decide it. A
        # price question with no subject is different: nothing in the results
        # can be known to be about the thing he means, so it asks instead.
        return profile.intent != "price"
    haystack = normalise(f"{context} {sentence}")
    if any(token in haystack for token in profile.product_tokens):
        return True
    # A name the table knows matches in any spelling it came in: «أنغامي» in
    # the question is «انغامي» in the sentence, and the alias table is what
    # says the two are one product. The bare spellings are not folded into
    # each other by the normaliser, so comparing identity is the only test
    # that holds for a name the table knows.
    from app.brain import claim_ledger  # local: the two would cycle

    wanted: set[str] = set()
    for token in profile.product_tokens:
        wanted |= claim_ledger.identity_of(token)
    if not wanted:
        return False
    return bool(wanted & claim_ledger.identity_of(haystack))


def _locale_matches(profile: QuestionProfile, sentence: str) -> bool:
    if profile.locale is None:
        return True
    markers = LOCALE_MARKERS.get(profile.locale, ())
    return any(has_marker(sentence, marker) for marker in markers)


def _period_matches(profile: QuestionProfile, sentence: str) -> bool:
    """A period the question names has to be the period the sentence names."""
    if profile.period is None:
        return True
    return _period_named(sentence) == profile.period


def _tiers_in(text: str | None) -> set[str]:
    found: set[str] = set()
    for tier, markers in TIER_MARKERS.items():
        if any(has_marker(text, marker) for marker in markers):
            found.add(tier)
    return found


def _tier_matches(profile: QuestionProfile, sentence: str) -> bool:
    """A named tier is a requirement, and a plain question never takes one
    tier's figure. A sentence that lists several tiers is the full table, so
    it answers a plain question."""
    tiers = _tiers_in(sentence)
    if profile.tier is None:
        return len(tiers) != 1
    return profile.tier in tiers


def domain_of(url: str | None) -> str:
    host = (urlparse(url or "").netloc or "").lower()
    return host[4:] if host.startswith("www.") else host


@dataclass(frozen=True)
class AnswerSource:
    """A sentence that answers the question, and where it came from."""

    sentence: str
    url: str
    domain: str
    origin: str = "snippet"
    # The product this page is itself about, as the search layer resolved it.
    # A page can only lend its authority to the product it is a page for: the
    # price on Shahid's subscribe page is a price of Shahid, not of whatever
    # the reply happens to be talking about.
    page_product: str = ""

    @property
    def official(self) -> bool:
        """True only for a sentence read from the page we fetched as the
        publisher's own page for this product. A domain string cannot make a
        source official: a youtube.com watch URL carrying a wrong figure is
        still a video, not the publisher."""
        return self.origin == "official"

    @property
    def arabic(self) -> bool:
        return bool(re.search(r"[\u0621-\u064A]", self.sentence))


# A page read pulls the whole page apart, so some "sentences" are menus:
# "Skip to content الرئيسية العروض دورات المقالات". They carry digits (a year,
# a count) and would otherwise pass as an answer.
NAVIGATION_MARKERS = (
    "skip to content", "table of contents", "تسجيل الدخول", "الرئيسية",
    "دعوة صديق", "سياسة الخصوصية", "اتصل بنا", "من نحن", "جميع الحقوق",
    "اقرأ أيضا", "مقالات ذات صلة", "شارك على",
)
MAX_SENTENCE_WORDS = 60


def looks_like_navigation(sentence: str) -> bool:
    lowered = normalise(sentence)
    if any(marker in lowered for marker in NAVIGATION_MARKERS):
        return True
    return len(lowered.split()) > MAX_SENTENCE_WORDS


def _candidate_text(candidate: Mapping[str, object]) -> str:
    for key in ("text", "sentence", "snippet"):
        value = candidate.get(key)
        if value:
            return str(value).strip()
    return ""


# A page that wants money before it answers is not evidence: its snippet is
# written to sell a subscription, not to state the price. The words are the
# common markers; the hosts are the ones that paywall almost everything.
_PAID_MARKERS = (
    "subscribe to continue",
    "subscription required",
    "premium only",
    "sign in to read",
    "for subscribers only",
    "اشترك للقراءة",
    "للمشتركين فقط",
)

_PAID_HOSTS = (
    "nytimes.com",
    "wsj.com",
    "ft.com",
    "bloomberg.com",
    "economist.com",
    "theathletic.com",
    "washingtonpost.com",
    "thetimes.co.uk",
    "medium.com",
)


def is_paid_walled(candidate: Mapping[str, object]) -> bool:
    """Whether this candidate comes from a page that is behind a paywall."""
    haystack = " ".join(
        str(candidate.get(key) or "")
        for key in ("text", "sentence", "context", "title")
    ).lower()
    if any(marker in haystack for marker in _PAID_MARKERS):
        return True
    url = str(candidate.get("url") or "").lower()
    host = url.split("//", 1)[-1].split("/", 1)[0].split(":", 1)[0]
    return any(host == paid or host.endswith("." + paid) for paid in _PAID_HOSTS)


# Words that hand a number over to a period: «120 كل شهر», «120 لمدة شهر».
_PERIOD_JOINERS = frozenset({"كل", "لمده", "خلال", "طول"})
_PERIOD_PREFIXES = ("بال", "فال", "وال", "كال", "لل", "ال")


def _is_period(unit: str) -> bool:
    """A period however he writes it: «شهر», «الشهر», «بالشهر», «للشهر», «شهريا»."""
    if unit in _PERIOD_UNITS:
        return True
    for prefix in _PERIOD_PREFIXES:
        if unit.startswith(prefix) and len(unit) > len(prefix) + 1:
            bare = unit[len(prefix):]
            if bare in _PERIOD_UNITS or (bare.endswith("ا") and bare[:-1] in _PERIOD_UNITS):
                return True
    return unit.endswith("ا") and unit[:-1] in _PERIOD_UNITS


def _is_counted_thing(unit: str) -> bool:
    """Is the word after a number a thing being counted?

    One rule for both spellings of a count: «مية وعشرين قناة» and «120 قناة»
    count channels, while «120 في الشهر», «120 كل شهر» and «120 وعشرين» count
    nothing: the word is money, a period, a word that only joins, or the next
    number of the chain.
    """
    from app.brain import grounding  # local: the two would cycle

    if not unit or unit == "و":
        return False
    if unit in _CURRENCY_UNITS or unit in _PERIOD_JOINERS or _is_period(unit):
        return False
    table = {normalise(word) for word in grounding.NUMBER_WORDS}
    bare = unit[1:] if unit.startswith("و") and unit not in table else unit
    if unit in table or bare in table:
        return False
    if _bare(unit) in FILLER_WORDS or _bare(bare) in FILLER_WORDS:
        return False
    return not _is_machinery(unit)


def _carries_a_count(sentence: str) -> bool:
    """A figure counting a thing: a unit that is neither money nor a period."""
    return any(_is_counted_thing(unit) for _num, unit in figures_of(sentence))


def carries_the_number_type(intent: str | None, sentence: str | None) -> bool:
    """The one rule for what number a question's intent needs in an answer.

    Price needs money, a count needs a counted thing, a date needs a date.
    Every reader of an intent asks here, so a new intent cannot be added
    without saying what number it needs. An intent with no entry needs none.
    """
    text = sentence or ""
    if intent == "price":
        return bool(price_numbers(text))
    if intent == "count":
        return _carries_a_count(text)
    if intent == "date":
        from app.brain import claim_ledger  # local: the two would cycle

        return bool(has_digit(text)) or claim_ledger._states_date(normalise(text))
    return True


def sources_that_answer(
    question: str | None,
    candidates: Iterable[Mapping[str, object]],
) -> list[AnswerSource]:
    """The sentences that answer this question, in the order they arrived."""
    profile = question_profile(question)
    accepted: list[AnswerSource] = []
    seen: set[str] = set()

    for candidate in candidates:
        sentence = _candidate_text(candidate)
        if not sentence or sentence in seen:
            continue
        if not has_digit(sentence) and not carries_a_word_figure(sentence):
            continue
        if looks_like_navigation(sentence):
            continue
        if is_paid_walled(candidate):
            continue
        context = str(candidate.get("context") or candidate.get("title") or "")
        url = str(candidate.get("url") or "")
        if not _product_matches(profile, sentence, context):
            continue
        if not _locale_matches(profile, sentence):
            continue
        # A money figure whose currency cannot be established must not answer
        # a question that named no country. The sentence has to say which
        # money it is talking about, in any language: "13.99 US dollars" fails
        # this not because a word list missed "dollars" but because the
        # sentence never states the local currency. A sentence that also
        # carries a non-money figure - a count, a date - stays usable for that
        # figure, so a real count is not lost because a price sits beside it.
        if _locale_named(question) is None and _money_shaped(sentence):
            if not is_local_currency("eg", sentence):
                # A decimal is not money by itself: it is money when it
                # carries a currency unit, and that case is already excluded
                # above. Refusing every decimal threw away 5.5%, 0.5% and
                # every other non-money figure the guard exists to protect.
                others = [
                    pair
                    for pair in figures_of(sentence)
                    if pair[1]
                    and pair[1] not in _CURRENCY_UNITS
                    and pair[1] not in _PERIOD_UNITS
                ]
                if not others:
                    continue
        if not _period_matches(profile, sentence):
            continue
        if not _tier_matches(profile, sentence):
            continue
        if not carries_the_number_type(profile.intent, sentence):
            continue
        seen.add(sentence)
        accepted.append(
            AnswerSource(
                sentence=sentence,
                url=url,
                domain=domain_of(url),
                origin=str(candidate.get("origin") or "snippet"),
                page_product=context,
            )
        )
    return accepted


def sentences(sources: Sequence[AnswerSource]) -> list[str]:
    return [source.sentence for source in sources]


def domains(sources: Sequence[AnswerSource]) -> list[str]:
    found: list[str] = []
    for source in sources:
        if source.domain and source.domain not in found:
            found.append(source.domain)
    return found


# The publisher's own page outranks a reseller or an aggregator: a reseller
# quoting 35 جنيه next to the real price is exactly the source that must not
# win.
def _numbers_of(source: AnswerSource) -> frozenset[str]:
    from app.brain import grounding

    return frozenset(grounding.numbers_in(source.sentence))


def rank(sources: Sequence[AnswerSource]) -> list[AnswerSource]:
    """Best source first.

    Order: the publisher's own page, then the number most sources agree on,
    then his language, then the shortest sentence.
    """
    if not sources:
        return []
    agreement: dict[frozenset[str], int] = {}
    for source in sources:
        key = _numbers_of(source)
        agreement[key] = agreement.get(key, 0) + 1
    return sorted(
        sources,
        key=lambda source: (
            tier_of(source.sentence) is not None,
            not source.official,
            -agreement.get(_numbers_of(source), 1),
            not source.arabic,
            len(source.sentence),
        ),
    )


def _best(sources: Sequence[AnswerSource]) -> AnswerSource | None:
    ranked = rank(sources)
    return ranked[0] if ranked else None


# Said instead of a source name when the figure in the reply is one he gave
# KEMET himself. Naming a page for it would claim confirmation the page never
# gave: the number is his, not the web's.
OWN_WORDS_LINE = "الرقم ده من اللي انت قلته قبل كده"


def source_line(sources: Sequence[AnswerSource]) -> str:
    """The one source the reply may name, as a domain, or empty."""
    best = _best(sources)
    if best is None or not best.domain:
        return ""
    return f"المصدر: {best.domain}"


def disagreement(sources: Sequence[AnswerSource]) -> list[str]:
    """Distinct figures among the accepted sources, when they do not agree.

    Three Egyptian pages quoting 35, 114.99 and 589.82 for the same question
    are not three sources for one answer, they are a reason not to answer.
    The publisher's own page settles it; without one, the honest line does.
    """
    if not sources:
        return []
    official = [source for source in sources if source.official]
    if official:
        # The publisher's page settles it among its own figures; it does not
        # silence a clash between the pages that are not the publisher.
        sources = official
    groups: dict[tuple, set[float]] = {}
    for source in sources:
        amount = monthly_amount(source.sentence)
        if amount is None:
            continue
        key = (tier_of(source.sentence), _period_named(source.sentence))
        groups.setdefault(key, set()).add(round(amount, 2))
    clashes = [sorted(values) for values in groups.values() if len(values) > 1]
    return [str(value) for value in clashes[0]] if clashes else []


PUBLISHERS = (
    (("يوتيوب", "youtube", "youtube premium"), "youtube.com"),
    (("نتفليكس", "netflix"), "netflix.com"),
    (("سبوتيفاي", "spotify"), "spotify.com"),
    (("ابل", "آبل", "apple", "icloud", "ايكلاود"), "apple.com"),
)




def publisher_domain(question: str | None) -> str:
    """The publisher's own domain when the question names one, else empty."""
    haystack = normalise(question)
    for words, domain in PUBLISHERS:
        if any(has_marker(haystack, normalise(word)) for word in words):
            return domain
    return ""


def _agreeing_domains(sources: Sequence[AnswerSource], best: AnswerSource) -> list[str]:
    """The domains carrying the same figure, tier and period as `best`."""
    amount = monthly_amount(best.sentence)
    if amount is None:
        return [best.domain] if best.domain else []
    key = (tier_of(best.sentence), _period_named(best.sentence), round(amount, 2))
    found: list[str] = []
    for source in sources:
        if monthly_amount(source.sentence) is None:
            continue
        other = (
            tier_of(source.sentence),
            _period_named(source.sentence),
            round(monthly_amount(source.sentence), 2),
        )
        if other == key and source.domain and source.domain not in found:
            found.append(source.domain)
    return found or ([best.domain] if best.domain else [])


def answer_allowed(
    question: str | None,
    sources: Sequence[AnswerSource],
    publisher_known: bool | None = None,
) -> bool:
    """Whether a price may be stated at all.

    The publisher's own page carrying the figure is always enough. Without
    it, two independent pages have to carry the same figure, and both are
    named in the reply: one page is not evidence, whatever it says about
    itself. When the question names a publisher whose own page we can reach
    (YouTube, Netflix, Spotify, Apple), a third-party page is never the
    price: if the publisher's page has no figure, there is no answer.
    """
    if not sources:
        return False
    # A date, a count or a duration is not money. The money rule below cannot
    # see any of them, so it would refuse a figure that two independent pages
    # state - the exact refusal he complained about. This gate answers what
    # the rest of the gate answers.
    if question_profile(question).intent != "price":
        return bool(allowed_sources(question, sources))
    # Bad evidence first, before any tier gets to count it.
    sources = usable_sources(sources)
    if not sources:
        return False
    if any(
        source.official and primary_price(source.sentence)
        for source in sources
    ):
        return True
    # Identifying the publisher is a precondition, not an exception: if we
    # know who publishes this product and we can reach their own site, only
    # their own figure answers. Two pages agreeing on a reseller's number is
    # evidence that they copied each other, not evidence about the price.
    known = (
        bool(publisher_domain(question))
        if publisher_known is None
        else publisher_known
    )
    if known:
        return False
    groups: dict[tuple, set[str]] = {}
    for source in sources:
        amount = monthly_amount(source.sentence)
        if amount is None:
            continue
        key = (tier_of(source.sentence), _period_named(source.sentence), round(amount, 2))
        groups.setdefault(key, set()).add(source.domain)
    return any(len(domains) >= 2 for domains in groups.values())



# ---------------------------------------------------------------------------
# Bad evidence, not just missing evidence
# ---------------------------------------------------------------------------

# A figure that existed is not the same as a figure that is true now. These
# are the two ways a source can exist and still be worthless: it is out of
# date, or it is a page that collects other people's prices instead of
# publishing its own.

STALE_CUES = (
    "السعر القديم",
    "سعر قديم",
    "قبل الزيادة",
    "قبل التغيير",
    "قبل الارتفاع",
    "كان بـ",
    "old price",
    "previous price",
    "used to cost",
)

# A domain that says "price", "compare" or "review" in its own name is in the
# business of collecting prices, not setting them.
AGGREGATOR_DOMAIN_MARKERS = (
    "price",
    "prices",
    "compare",
    "comparison",
    "review",
    "coupon",
    "discount",
    "deals",
    "offers",
)

# A cheap first pass only, not the rule itself. The rule is the page's
# behaviour - promo and old-price cues, and a page that advertises the
# product it prices - which catches pages with ordinary names. This list is
# named because he hit them: a listicle that copied a number nobody published.
AGGREGATOR_DOMAINS = ("aiblaraby.com",)

# A page that sells the thing it is pricing is advertising, not reporting.
ADVERT_CUES = (
    "خصم",
    "كوبون",
    "كود خصم",
    "اشتري",
    "اشترك الآن",
    "احصل على",
    "عرض خاص",
    "offre",
    "coupon",
    "discount",
    "promo code",
    "buy now",
    "sign up now",
    "limited offer",
)

STALE_YEAR_MARGIN = 1

# Staleness is a property of figures that decay, not of facts. A price, a
# rate, a count or a capacity is wrong once it is old; a law, a date, a
# timetable or a named fact does not go bad with age, and refusing a 2019 law
# for being old would be the same mistake in the other direction.
DECAYING_MARKERS = (
    "سعر",
    "سعر الصرف",
    "السعر",
    "تكلفة",
    "رسوم",
    "اشتراك",
    "نسبة",
    "فائدة",
    "عدد",
    "تعداد",
    "سكان",
    "سعة",
    "مخزون",
    "متاح",
    "price",
    "cost",
    "rate",
    "fee",
    "population",
    "capacity",
)


def carries_decaying_figure(sentence: str | None) -> bool:
    """Whether this sentence holds a figure that goes stale with time.

    The public name for the rule: money, rates, percentages, fees. Memory
    ageing asks this question, so it does not keep a second copy of the
    markers that would drift from this one.
    """
    return _is_decaying(sentence)


def _is_decaying(sentence: str | None) -> bool:
    """Whether this sentence carries a figure that goes stale with time."""
    text = normalise(sentence)
    if monthly_amount(sentence) is not None:
        return True
    if "%" in (sentence or "") or "٪" in (sentence or "") or "بالمية" in text:
        return True
    return any(has_marker(text, normalise(marker)) for marker in DECAYING_MARKERS)


def _years_in(text: str | None) -> list[int]:
    """Years written in Latin or Arabic-Indic digits."""
    found: list[int] = []
    for match in re.findall(r"\b(20[0-9]{2})\b", text or ""):
        found.append(int(match))
    for match in re.findall(r"[\u0662\u0660][\u0660-\u0669]{3}", text or ""):
        found.append(int("".join(str(int(ch) - 0x0660) for ch in match)))
    return found


def is_stale(sentence: str | None, today: date | None = None) -> bool:
    """A sentence about a figure that no longer applies.

    Only figures that decay are aged out. A sentence with no decaying figure
    in it is never stale, whatever year it mentions: a law from 2019 is still
    the law.
    """
    text = normalise(sentence)
    if any(has_marker(text, normalise(cue)) for cue in STALE_CUES):
        return True
    if not _is_decaying(sentence):
        return False
    moment = today or datetime.now(timezone.utc).date()
    years = _years_in(sentence)
    if years and max(years) < moment.year - STALE_YEAR_MARGIN:
        return True
    return False


def is_aggregator(source: "AnswerSource") -> bool:
    """A page that collects prices rather than publishing one.

    Also true for a page that advertises the product it is pricing: an offer
    price is a promotion, not the price, and a discount code next to a figure
    is the page telling you it wants to sell you something.
    """
    domain = (source.domain or "").lower()
    if any(domain == bad or domain.endswith("." + bad) for bad in AGGREGATOR_DOMAINS):
        return True
    head = domain.split(".")[0]
    if any(marker in head for marker in AGGREGATOR_DOMAIN_MARKERS):
        return True
    text = normalise(source.sentence)
    return any(has_marker(text, normalise(cue)) for cue in ADVERT_CUES)


def usable_sources(sources: Sequence["AnswerSource"]) -> list["AnswerSource"]:
    """The sources that can carry a figure at all."""
    return [
        source
        for source in sources
        if not is_stale(source.sentence) and not is_aggregator(source)
    ]


def allowed_sources(
    question: str | None, sources: Sequence[AnswerSource]
) -> list[AnswerSource]:
    """The sentences a figure may be taken from, by the three-tier rule.

    The organisation's own site for the claim is enough on its own. Without
    it, two independent secondary sources have to state the same figure.
    One secondary source is never enough for a specific figure, whatever it
    calls itself. Everything else is dropped, so a number whose only support
    was dropped cannot be stated.
    """
    if not sources:
        return []
    # Out-of-date pages and price collectors are not evidence, however many
    # of them there are. This runs before the tiers, so a stale or collected
    # figure cannot become the answer by agreeing with another copy of itself.
    sources = usable_sources(sources)
    primary = [source for source in sources if source.official]
    if primary:
        return primary
    groups: dict[tuple, list[AnswerSource]] = {}
    for source in sources:
        amount = monthly_amount(source.sentence)
        if amount is None:
            # Not money. A date, a count, a duration or a percentage is
            # compared as the whole set of figures the sentence states, with
            # their units: the money rule cannot see any of them, and a
            # widened gate that refuses a date is the same refusal he
            # complained about.
            continue
        key = (tier_of(source.sentence), _period_named(source.sentence), round(amount, 2))
        groups.setdefault(key, []).append(source)
    kept: list[AnswerSource] = []
    for group in groups.values():
        if len({source.domain for source in group}) >= 2:
            kept.extend(group)
    # A figure with no word after it is not evidence of anything on its own,
    # and two such numbers in unrelated sentences are not agreement. A set
    # agrees with another when the shared pairs are equal and one set is
    # contained in the other, so a page stating one extra figure still agrees.
    # Only figures stated with a unit can agree. A number with nothing after
    # it is not a date, a count or a duration, so it says nothing.
    stated = [
        (frozenset(pair for pair in figures_of(source.sentence) if pair[1]), source)
        for source in sources
        if monthly_amount(source.sentence) is None
    ]
    for figures, source in stated:
        if not figures:
            continue
        for other_figures, other in stated:
            if other is source or other.domain == source.domain:
                continue
            if not other_figures:
                continue
            if figures <= other_figures or other_figures <= figures:
                kept.append(source)
                break
    return kept


def figure_allowed(question: str | None, sources: Sequence[AnswerSource]) -> bool:
    """Whether a specific figure may be stated at all."""
    return bool(allowed_sources(question, sources))


def citation_label(source: AnswerSource) -> str:
    """What this source actually is, in words he can check.

    A search snippet is not a page anyone read: labelling it as the source
    would claim evidence the app does not have.
    """
    if source.origin == "official":
        return "الصفحة الرسمية"
    if source.origin == "page":
        return "صفحة مقروءة"
    return "نتيجة بحث"


def naming_line(question: str | None, sources: Sequence[AnswerSource]) -> str:
    """What the reply says about where the figure came from."""
    best = _best(sources)
    if best is None:
        return ""
    if best.official:
        return f"المصدر الرسمي: {best.domain}"
    named = _agreeing_domains(sources, best)
    if len(named) >= 2:
        return "المصادر: " + " و ".join(named[:2])
    if not named:
        return ""
    if citation_label(best) == "نتيجة بحث":
        return f"من نتيجة بحث: {named[0]}"
    return f"المصدر: {named[0]}"


_CLAUSE_WORD = re.compile(r"^و(.{2,})$")


def _clauses(sentence: str) -> list[str]:
    """The sentence split where an Arabic conjunction starts a new clause.

    "فيه 40 قناة وسعره 13.99 دولار" is two statements: a count, and a price.
    """
    clauses: list[str] = []
    current: list[str] = []
    for word in (sentence or "").split():
        if current and _CLAUSE_WORD.match(word):
            clauses.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        clauses.append(" ".join(current))
    return clauses


def answer_clause(sentence: str | None, question: str | None) -> str:
    """The part of a sentence that answers this question.

    A count or a date question is answered by the count or the date. A price
    that happens to sit in the same sentence is not part of that answer, and
    quoting it back reads as if the price were the answer, so it is left out.
    A price question keeps the whole sentence: there the price is the point.

    Nothing is dropped when the remainder would carry no figure at all, so a
    sentence that cannot be split safely is quoted as it stands rather than
    losing its answer.
    """
    body = (sentence or "").strip()
    if not body:
        return body
    if _intent(question) == "price":
        return body
    if not _money_shaped(body):
        return body
    kept = [clause for clause in _clauses(body) if not _money_shaped(clause)]
    trimmed = " ".join(kept).strip(" ،,")
    if trimmed and has_digit(trimmed):
        return trimmed
    return body


def number_answer(
    question: str | None,
    sources: Sequence[AnswerSource],
    publisher_known: bool | None = None,
) -> str:
    """A price answer built from the accepted sentence, decided in code.

    Used when the model's own wording could not be kept: the number is the
    one the source printed, quoted, with the domain it came from. Empty when
    the sources do not agree, so the caller sends the honest line instead.
    """
    # Nothing dropped by the evidence check may be quoted back.
    sources = usable_sources(sources)
    if disagreement(sources) or not answer_allowed(
        question, sources, publisher_known=publisher_known
    ):
        return ""
    best = _best(sources)
    if best is None:
        return ""
    sentence = re.sub(
        r"\s+", " ", answer_clause(best.sentence, question)
    ).strip()
    if len(sentence) > 220:
        sentence = sentence[:220].rsplit(" ", 1)[0] + "…"
    line = naming_line(question, sources)
    return f"{sentence} ({line})." if line else f"{sentence}."


# ---------------------------------------------------------------------------
# What the reply may say about sources
# ---------------------------------------------------------------------------

_SENTENCE_SPLIT = re.compile(r"(?<=[.!؟?؛;\n])\s+")
_DOMAIN_IN_TEXT = re.compile(
    r"\b((?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"(?:com|net|org|eg|gov|edu|info|io|co|me|ly|tv|news|site|app))\b",
    re.I,
)


def strip_foreign_sources(
    reply: str | None, sources: Sequence[AnswerSource]
) -> tuple[str, list[str]]:
    """Drop a sentence that names a source other than the accepted one."""
    allowed = set(domains(sources))
    text = (reply or "").strip()
    if not text or not allowed:
        return text, []

    kept: list[str] = []
    dropped: list[str] = []
    for sentence in _SENTENCE_SPLIT.split(text):
        if not sentence.strip():
            continue
        named = {
            match.group(1).lower().removeprefix("www.")
            for match in _DOMAIN_IN_TEXT.finditer(sentence)
        }
        wrong = {name for name in named if name not in allowed}
        if wrong:
            dropped.extend(sorted(wrong))
            continue
        kept.append(sentence.strip())
    return " ".join(kept).strip(), dropped


# "Go ask someone else" in answer to a price is not an answer. The object of
# the ask is usually an institution with nothing to do with the question.
_ASK_VERBS = (
    "اسال", "اتصل", "كلم", "تواصل", "راسل", "استفسر", "شوف", "زور",
    "ابحث في",
)


def strip_ask_someone_else(reply: str | None) -> tuple[str, list[str]]:
    """Drop a clause that sends him to ask a third party about a number.

    Only the clause after the ask verb goes. A number before it is real
    information and stays.
    """
    text = (reply or "").strip()
    if not text:
        return "", []

    kept: list[str] = []
    dropped: list[str] = []
    for sentence in _SENTENCE_SPLIT.split(text):
        if not sentence.strip():
            continue
        cut = None
        for verb in _ASK_VERBS:
            found = re.search(
                r"(?<!\w)" + re.escape(verb) + r"(?!\w)", normalise(sentence)
            )
            if found and (cut is None or found.start() < cut):
                cut = found.start()
        if cut is None:
            kept.append(sentence.strip())
            continue
        # The cut is measured on the normalised text, so the head is taken
        # from it too; it is the same words without the diacritics.
        head = normalise(sentence)[:cut].strip().rstrip("،, و").strip()
        dropped.append(sentence[cut:].strip())
        if head and has_digit(head):
            kept.append(head)
    return " ".join(kept).strip(), dropped
