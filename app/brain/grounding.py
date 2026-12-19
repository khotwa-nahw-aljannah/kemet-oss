"""What a reply is allowed to assert.

The owner's complaint about KEMET was specific: it gives prices and times
that nobody told it. A prompt sentence cannot stop that, because the model
always finds something plausible to say. This module is the code-level
guard: every number in a reply has to be traceable to something the bot was
actually given in that turn, or the sentence carrying it is dropped.

Inputs that count as sources:

  * the inbound message itself,
  * the stored memories that were put in the prompt,
  * the conversation history that was put in the prompt,
  * the web search results that were put in the prompt.

Anything else is an invention, and an invented price is worse than an
honest "مش متأكد".
"""

from __future__ import annotations

import re
from typing import Iterable, Sequence

# Arabic-Indic and Eastern Arabic-Indic digits both map to ASCII.
_DIGIT_MAP = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
    "01234567890123456789",
)

_NUMBER = re.compile(r"\d+(?:[.,٫]\d+)*")
# Sentence boundaries for Arabic and Latin text.
_SENTENCE_SPLIT = re.compile(r"(?<=[.!؟?؛;])\s+|\n+")
_BREAK = re.compile(r"(?<=[.!؟?؛;])\s+|\n+")


def _split_keeping_breaks(text: str) -> list[tuple[str, str]]:
    """Sentences with the break that follows each: a newline ends a sentence.

    The break is kept so that what survives a cut is joined the way it was
    written: a line stays a line, a sentence stays beside its neighbour.
    """
    out: list[tuple[str, str]] = []
    last = 0
    for match in _BREAK.finditer(text):
        out.append((text[last : match.start()], match.group(0)))
        last = match.end()
    out.append((text[last:], ""))
    return out


def _join_kept(kept: list[tuple[str, str]]) -> str:
    """Join kept sentences, each followed by the break it had (a line break
    survives; any other gap is one space)."""
    pieces: list[str] = []
    for index, (sentence, brk) in enumerate(kept):
        pieces.append(sentence)
        if index < len(kept) - 1:
            pieces.append("\n" if "\n" in brk else " ")
    return "".join(pieces).strip()


# A refusal is a result, not an offer: he asked for the search to keep going,
# so the holding line carries the promise and this line ends the thread with
# what actually happened. No question at the end of it.
# تيرن مافيهوش بحث: مانقولش «دورت» أصلاً، ومانقولش «مفيش مصدر» لسؤال
# مابيحتاجش مصدر. بنطلب تفصيل بدل ما نخترع ادّعاء عن بحث. (١٩ ديسمبر ٢٠٢٦)
NO_SEARCH_ASK_MORE = (
    "محتاج أفهم منك أكتر: إيه اللي عايز تعمله بالظبط؟ "
    "قولي بالتفصيل وأنا أبدأ معاك."
)

HONEST_UNCERTAIN = (
    "دورت وملقيتش مصدر واضح للسؤال ده. "
    "جرّب تسأل بشكل تاني أو تحدد أكتر."
)

# A price question that asks whether the figure includes tax has no answer the
# ledger can support: nothing it holds records tax-inclusive against
# tax-exclusive, so the figure would be presented with a meaning attached that
# no source gave it.
TAX_SILENT = (
    "لقيت السعر بس المصدر مش بيقول لو فيه ضريبة. "
    "مش هقدر أأكد الرقم النهائي."
)

def missing_side(product: str) -> str:
    """He asked about two things and nothing was found for one of them."""
    return f"ملقيتش سعر {product} في مصدر واضح."


def missing_side(product: str) -> str:
    """He asked about two things and nothing was found for one of them."""
    return f"ملقيتش سعر {product} في مصدر واضح."


def found_without_figure(products: str | None = None) -> str:
    """Something was read this turn, so nothing was not found.

    The stall line says «دورت وملقيتش حاجة», and in a turn that accepted a
    source that sentence is false about what the system did, whatever it is
    true about the figure.
    """
    if not products:
        # A count question names no product: the sentence is still something
        # the search found, and the old stall line said it found nothing.
        return "لقيت صفحات فيها أرقام، بس مفيهاش رقم يجاوب سؤالك بالظبط."
    return f"لقيت صفحات عن {products}، بس مفيهاش رقم يجاوب سؤالك بالظبط."


FOUND_BUT_NO_FIGURE = (
    "لقيت صفحات بس مفيهاش السعر. "
    "حدد الموديل أو السوق وأنا أدور تاني."
)


def periods_disagree() -> str:
    """Two figures over different spans are not two figures to compare."""
    return (
        "الرقمين مش على نفس المدة، فمقارنتهم مش هتطلع صح. "
        "قولي المدة اللي تقصدها."
    )


NO_SEARCH_INSTRUCTION = (
    "مفيش نتايج بحث متاحة دلوقتي. لو السؤال محتاج رقم أو سعر أو ميعاد، "
    "قول إنك مش متأكد وإنك محتاج تدور، ومتكتبش أي رقم من دماغك."
)


def normalise(text: str | None) -> str:
    """Digits to ASCII, so ١٢ and 12 are the same number."""
    return (text or "").translate(_DIGIT_MAP)


def numbers_in(text: str | None) -> set[str]:
    """Every number written in the text, normalised.

    Thousands separators and the Arabic decimal separator are removed, so
    "1,200" and "1200" compare equal, and "٤٩" equals "49".
    """
    found: set[str] = set()
    for match in _NUMBER.finditer(normalise(text)):
        raw = match.group(0).replace(",", "").replace("٫", ".")
        if not raw:
            continue
        found.add(raw)
        if "." in raw:
            whole, _, fraction = raw.partition(".")
            if whole:
                found.add(whole)
            trimmed = fraction.rstrip("0")
            if trimmed:
                found.add(f"{whole}.{trimmed}")
    return found


def allowed_numbers(sources: Iterable[str | None]) -> set[str]:
    allowed: set[str] = set()
    for source in sources:
        allowed |= numbers_in(source)
    return allowed


def unsupported_numbers(
    reply: str | None, sources: Sequence[str | None] | Iterable[str | None]
) -> list[str]:
    """Numbers the reply states that no source contains, in reply order."""
    allowed = allowed_numbers(sources)
    seen: list[str] = []
    for number in _NUMBER.finditer(normalise(reply)):
        raw = number.group(0).replace(",", "").replace("٫", ".")
        if raw in allowed:
            continue
        if raw not in seen:
            seen.append(raw)
    return seen


def strip_unsupported(
    reply: str | None, sources: Sequence[str | None] | Iterable[str | None]
) -> tuple[str, list[str]]:
    """Drop every sentence that states a number no source backs.

    Returns the cleaned reply and the numbers that were removed. When the
    whole reply is dropped the caller is expected to send an honest line
    instead of silence.
    """
    text = (reply or "").strip()
    if not text:
        return "", []

    allowed = allowed_numbers(sources)
    kept: list[tuple[str, str]] = []
    removed: list[str] = []

    for sentence, brk in _split_keeping_breaks(text):
        if not sentence.strip():
            continue
        bad = [
            match.group(0).replace(",", "").replace("٫", ".")
            for match in _NUMBER.finditer(normalise(sentence))
            if match.group(0).replace(",", "").replace("٫", ".") not in allowed
        ]
        if bad:
            for number in bad:
                if number not in removed:
                    removed.append(number)
            continue
        kept.append((sentence.strip(), brk))

    return _join_kept(kept), removed


# Numbers written as words, next to a unit, are the same claim as digits.
# Only the unit-adjacent form counts, so ordinary speech ("واحد صاحبي") is
# not mistaken for a price.
NUMBER_WORDS = {
    "واحد": 1, "اتنين": 2, "اثنين": 2, "تلاتة": 3, "ثلاثة": 3,
    "اربعة": 4, "أربعة": 4, "خمسة": 5, "ستة": 6, "سبعة": 7,
    "تمانية": 8, "ثمانية": 8, "تسعة": 9, "عشرة": 10,
    "حداشر": 11, "احداشر": 11, "أحد عشر": 11, "احد عشر": 11,
    "اتناشر": 12, "اثناشر": 12, "اثنا عشر": 12, "اتنا عشر": 12,
    "تلاتاشر": 13, "ثلاثتاشر": 13, "ثلاثة عشر": 13,
    "اربعتاشر": 14, "أربعتاشر": 14, "أربعة عشر": 14,
    "خمستاشر": 15, "خمسة عشر": 15,
    "ستاشر": 16, "ستة عشر": 16,
    "سبعتاشر": 17, "سبعة عشر": 17,
    "تمانتاشر": 18, "ثمانتاشر": 18, "ثمانية عشر": 18,
    "تسعتاشر": 19, "تسعة عشر": 19,
    "عشرين": 20,
    "عشرون": 20, "تلاتين": 30, "ثلاثين": 30, "اربعين": 40, "أربعين": 40,
    "خمسين": 50, "ستين": 60, "سبعين": 70, "تمانين": 80, "ثمانين": 80,
    "تسعين": 90, "مية": 100, "مائة": 100, "ميتين": 200, "مئتين": 200,
    "ألف": 1000, "الف": 1000, "ألفين": 2000, "الفين": 2000,
    "مليون": 1000000,
}

UNITS = (
    "جنيه", "دولار", "ريال", "درهم", "يورو", "دينار", "قرش",
    "ساعة", "دقيقة", "كيلو", "متر", "يوم", "شهر", "سنة",
)

_WORD_NUMBER = re.compile(
    r"(?P<word>" + "|".join(sorted(NUMBER_WORDS, key=len, reverse=True)) + r")"
    r"\s+(?P<unit>" + "|".join(UNITS) + r")"
)


def word_numbers_in(text: str | None) -> list[tuple[str, int]]:
    """The number words in a text that a student could act on, with their value.

    Two readers, unioned. The unit-adjacent reader is the old one («خمسين
    جنيه»). The grammar reader (number_words.figures) reads the whole closed
    class of number words as one figure per phrase («مية وعشرين», «نص مليون»)
    and puts each in a tier; only the HARD tier counts here: money, a plan or
    offer feature, a date or deadline, a grade, a page or lesson. A SOFT figure
    («في تلات حاجات») is background and is never cut.
    """
    from app.brain import number_words  # local: number_words imports sourcing
    from app.brain.sourcing import normalise as _norm

    found: list[tuple[str, int]] = []
    for match in _WORD_NUMBER.finditer(text or ""):
        word = match.group("word")
        found.append((word, NUMBER_WORDS[word]))
    for figure in number_words.figures(text):
        if figure.tier == number_words.HARD:
            # «ألفين جنيه»: the old reader already has this figure
            if any(
                value == figure.value and _norm(word) in figure.phrase
                for word, value in found
            ):
                continue
            item = (figure.phrase, figure.value)
            if item not in found:
                found.append(item)
    return found


_EN_MULT = {
    "k": 10**3, "thousand": 10**3, "m": 10**6, "mn": 10**6, "mil": 10**6,
    "million": 10**6, "b": 10**9, "bn": 10**9, "billion": 10**9,
    "trillion": 10**12, "t": 10**12,
}
_EN_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
}
_EN_FIGURE = re.compile(
    r"(?<![A-Za-z0-9])(?P<num>\d+(?:[.,]\d+)?|" + "|".join(_EN_WORDS) + r")"
    r"\s*(?P<mult>" + "|".join(sorted(_EN_MULT, key=len, reverse=True)) + r")(?![A-Za-z])",
    re.I,
)


def english_values(text: str | None) -> set[str]:
    """Figures a source writes with an English multiplier, as digits.

    «10M», «10 million», «4k», «ten million» are 10000000, 10000000, 4000 and
    10000000, so an Arabic «10 مليون» is matched by value, not by spelling.
    """
    out: set[str] = set()
    for match in _EN_FIGURE.finditer(text or ""):
        raw = match.group("num").lower()
        base = _EN_WORDS.get(raw)
        if base is None:
            try:
                base = float(raw.replace(",", ""))
            except ValueError:
                continue
        total = int(base * _EN_MULT[match.group("mult").lower()])
        out.add(str(total))
    return out


def _every_word_value(text: str | None) -> set[str]:
    """Every figure a source states in words, of any tier, as digits.

    What a source says is support whatever tier it would have as a claim.
    """
    from app.brain import number_words  # local: number_words imports sourcing

    values = {str(value) for _, value in word_numbers_in(text)}
    values |= {str(figure.value) for figure in number_words.figures(text)}
    values |= english_values(text)
    return values


def unsupported_word_numbers(
    reply: str | None, sources: Sequence[str | None] | Iterable[str | None]
) -> list[str]:
    """Number words in the reply that no source says, as words or digits."""
    source_text = " ".join(source or "" for source in sources)
    allowed_words = {word for word, _ in word_numbers_in(source_text)}
    allowed_values = numbers_in(source_text)
    allowed_values |= _every_word_value(source_text)

    bad: list[str] = []
    for word, value in word_numbers_in(reply):
        if word in allowed_words:
            continue
        if str(value) in allowed_values:
            continue
        if word not in bad:
            bad.append(word)
    return bad


def strip_unsupported_word_numbers(
    reply: str | None, sources: Sequence[str | None] | Iterable[str | None]
) -> tuple[str, list[str]]:
    """Same sentence rule as strip_unsupported, for written-out numbers."""
    text = (reply or "").strip()
    if not text:
        return "", []

    source_list = list(sources)
    source_text = " ".join(source or "" for source in source_list)
    allowed_words = {word for word, _ in word_numbers_in(source_text)}
    allowed_values = numbers_in(source_text)
    allowed_values |= _every_word_value(source_text)

    kept: list[tuple[str, str]] = []
    removed: list[str] = []
    for sentence, brk in _split_keeping_breaks(text):
        if not sentence.strip():
            continue
        bad = [
            word
            for word, value in word_numbers_in(sentence)
            if word not in allowed_words and str(value) not in allowed_values
        ]
        if bad:
            for word in bad:
                if word not in removed:
                    removed.append(word)
            continue
        kept.append((sentence.strip(), brk))

    return _join_kept(kept), removed
