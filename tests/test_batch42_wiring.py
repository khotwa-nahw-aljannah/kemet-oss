"""Batch 42: the number-word reader is on the cut path.

Before, grounding.word_numbers_in read only a number word right before a unit
from a short list, so «الاشتراك مية وعشرين في الشهر» (a price in words with no
unit after it) was never read and shipped uncut. Now every HARD figure the
reader finds counts; a SOFT one never does.
"""

from __future__ import annotations

import pytest

from app.brain import grounding

CUT = [
    "الاشتراك مية وعشرين في الشهر.",
    "الاشتراك مية وعشرين بالشهر.",
    "الاشتراك مية وعشرين كل شهر.",
    "الاشتراك مية وعشرين لمدة شهر.",
    "بيتكلف مية وعشرين في الشهر.",
    "الباقة فيها مية وعشرين قناة.",
    "الباقة فيها مية وعشرين.",
    "الباقة فيها ألف وميتين قناة.",
    "الباقة فيها ستين قناة.",
    "الباقة فيها عشرة قنوات.",
    "النتيجة هتطلع بعد تلات ايام.",
    "الدرجة النهائية مية.",
    "الرقم اللي في الصفحة عشرين.",
    "الامتحان في سنة الفين وستة وعشرين.",
    "نتفليكس اتأسست سنة الفين وسبعة.",
]

KEPT = [
    "في تلات حاجات لازم تعملها.",
    "نتفليكس عندها تلاتين مليون.",
    "مصر فيها تسعين مليون نسمة.",
    "نتفليكس عندها تلاتين مليون مشترك.",
    "اقرا صفحة واسمعه، خمس دقايق وخلاص.",
    "والحسنة بعشرة وكام صفحة بتفرق.",
    "ألف شكر على المساعدة.",
    "واحد صاحبي قال كده.",
]


@pytest.mark.parametrize("sentence", CUT)
def test_a_hard_figure_in_words_with_no_source_is_cut(sentence):
    cleaned, removed = grounding.strip_unsupported_word_numbers(sentence, [])
    assert removed, sentence
    assert cleaned == ""


@pytest.mark.parametrize("sentence", KEPT)
def test_a_soft_figure_in_words_is_never_cut(sentence):
    cleaned, removed = grounding.strip_unsupported_word_numbers(sentence, [])
    assert removed == [], sentence
    assert cleaned == sentence


@pytest.mark.parametrize(
    "sentence,source",
    [
        ("الاشتراك مية وعشرين في الشهر.", "اشتراك YouTube Premium: 120 جنيه / شهر"),
        ("الاشتراك مية وعشرين في الشهر.", "الاشتراك مية وعشرين جنيه في الشهر"),
        ("الباقة فيها مية وعشرين قناة.", "الباقة فيها 120 قناة"),
        ("الدرجة النهائية مية.", "الدرجة النهائية 100"),
    ],
)
def test_the_same_figure_in_a_source_keeps_the_sentence(sentence, source):
    cleaned, removed = grounding.strip_unsupported_word_numbers(sentence, [source])
    assert removed == [], (sentence, source)
    assert cleaned == sentence


def test_a_different_figure_in_the_source_does_not_support_it():
    cleaned, removed = grounding.strip_unsupported_word_numbers(
        "الاشتراك مية وعشرين في الشهر.", ["الاشتراك 49 جنيه في الشهر"]
    )
    assert removed
    assert cleaned == ""


def test_only_the_sentence_with_the_hard_figure_goes():
    cleaned, removed = grounding.strip_unsupported_word_numbers(
        "أهلا يا أحمد. الاشتراك مية وعشرين في الشهر. في تلات حاجات مهمة.", []
    )
    assert cleaned == "أهلا يا أحمد. في تلات حاجات مهمة."
    assert removed


def test_one_figure_is_reported_once():
    _, removed = grounding.strip_unsupported_word_numbers(
        "اللابتوب ده ألفين جنيه.", []
    )
    assert removed == ["ألفين"]


def test_a_reader_figure_in_a_source_supports_a_digit_and_a_word_alike():
    """A source that says it in words supports the same figure in words."""
    assert grounding.unsupported_word_numbers(
        "الباقة فيها مية وعشرين قناة.", ["الباقة فيها مية وعشرين قناة"]
    ) == []


from app.brain import number_words  # noqa: E402


@pytest.mark.parametrize(
    "text,value",
    [
        ("الباقة 10 آلاف حرف في الشهر", 10000),
        ("سعره 20 ألف جنيه", 20000),
        ("بـ 3 مية جنيه", 300),
        ("صفحة في الكتاب عشرين", 20),
    ],
)
def test_a_digit_then_a_number_word_is_one_figure_with_the_whole_value(text, value):
    assert [f.value for f in number_words.figures(text)] == [value]


@pytest.mark.parametrize("text", ["الباقة فيها 120 وعشرين", "الباقة فيها 120 ومية"])
def test_a_digit_then_a_joined_fragment_is_not_a_smaller_figure(text):
    # the fragment restates the digits, so the figure reported is 120, never
    # the smaller part, and it is never missing from the report
    assert [f.value for f in number_words.figures(text)] == [120]


def test_10_thousand_characters_is_grounded_by_a_source_that_says_the_same():
    cleaned, removed = grounding.strip_unsupported_word_numbers(
        "الباقة المجانية 10 آلاف حرف في الشهر.", ["Free plan: 10,000 characters per month"]
    )
    assert removed == []
    assert cleaned == "الباقة المجانية 10 آلاف حرف في الشهر."


def test_a_newline_ends_a_sentence_and_one_bad_line_does_not_take_the_block():
    reply = (
        "- الأول مجاني تماما\n- التاني بخمسين جنيه في الشهر\n"
        "- التالت مفيش فيه سعر\n- الرابع كمان مجاني"
    )
    cleaned, removed = grounding.strip_unsupported_word_numbers(reply, [])
    assert removed
    assert cleaned == "- الأول مجاني تماما\n- التالت مفيش فيه سعر\n- الرابع كمان مجاني"
    cleaned, removed = grounding.strip_unsupported(
        "- الأول مجاني\n- التاني بـ 50 جنيه\n- التالت مجاني", []
    )
    assert cleaned == "- الأول مجاني\n- التالت مجاني"


@pytest.mark.parametrize(
    "text",
    [
        "صفحة في الكتاب عشرين",
        "حل صفحة عشرين ومسألة تلاتة",
        "افتح صفحة رقم عشرين",
    ],
)
def test_a_page_reference_with_words_between_is_still_hard(text):
    figs = number_words.figures(text)
    assert figs and all(f.tier == number_words.HARD for f in figs), figs


@pytest.mark.parametrize(
    "text,values",
    [
        ("10M Shorts views", {"10000000"}),
        ("10 million views", {"10000000"}),
        ("ten million views", {"10000000"}),
        ("4k hours", {"4000"}),
        ("1.5 billion", {"1500000000"}),
        ("a 10-minute video", set()),
        ("May 2026", set()),
    ],
)
def test_english_multipliers_in_a_source_read_as_their_value(text, values):
    assert grounding.english_values(text) == values


def test_the_monetisation_line_survives_when_the_source_says_it_in_english():
    reply = "1000 مشترك + (4000 ساعة مشاهدة في سنة، أو 10 مليون مشاهدة شورتس في 90 يوم)."
    source = "Requirements: 1,000 subscribers and 4,000 watch hours in 12 months, or 10M Shorts views in 90 days"
    cleaned, removed = grounding.strip_unsupported_word_numbers(reply, [source])
    assert removed == []
    assert cleaned == reply


def test_a_number_after_a_bare_رقم_is_speech_not_a_claim():
    """His own words, listing reciters: nothing here is a date, a page, a
    grade or money, so the line must be delivered whole."""
    line = "ورقم اثنين حلو قوي وثلاثه حلو قوي برده"
    assert [f.tier for f in number_words.figures(line)] == [number_words.SOFT] * 2
    assert grounding.strip_unsupported_word_numbers(line, [])[0] == line


def test_a_calendar_name_alone_does_not_make_a_number_a_date():
    """«تقويم هجري ماشي ثمانية» is choosing a calendar. The 708-character
    message it sits in used to be cut to nothing on this word."""
    line = "تقويم هجري ماشي ثمانية لا برده سمعت التطبيق ماشي ورقم 10 برده كويسه"
    assert [f.tier for f in number_words.figures(line)] == [number_words.SOFT]
    assert grounding.strip_unsupported_word_numbers(line, [])[0] == line


@pytest.mark.parametrize(
    "line",
    ["بعد ثمانية ايام الامتحان", "التسليم تاريخ ثمانية", "الامتحان في الفين وستة وعشرين"],
)
def test_a_real_date_is_still_hard(line):
    figs = number_words.figures(line)
    assert figs and all(f.tier == number_words.HARD for f in figs), figs


def test_his_quran_reply_survives_the_word_page_next_to_an_idiom():
    """The exact order he used: «صفحة» sits in the window before «بعشرة», so
    the idiom has to be consulted before the tier, not after it."""
    reply = "يسطا ورد القرآن 📖 اقرا شوية واسمع شوية، حتى كام صفحة بتفرق، والحسنة بعشرة 🤍"
    assert number_words.figures(reply) == []
    cleaned, removed = grounding.strip_unsupported_word_numbers(reply, [])
    assert removed == [] and cleaned == reply


def test_the_idiom_alone_is_not_a_figure():
    assert number_words.figures("والحسنة بعشرة") == []


@pytest.mark.parametrize(
    "line",
    ["الاجازة يوم ثمانية", "هسلم يوم ثمانية", "الاجازة شهر ثمانية", "ميعاد الامتحان هجري تمانية"],
)
def test_a_time_unit_on_either_side_of_the_number_is_a_date(line):
    figs = number_words.figures(line)
    assert figs and all(f.tier == number_words.HARD for f in figs), figs


def test_the_digit_is_reported_when_a_joined_fragment_restates_it():
    figs = number_words.figures("الباقة فيها 120 وعشرين")
    assert [(f.value, f.tier) for f in figs] == [(120, number_words.HARD)]


@pytest.mark.parametrize(
    "line",
    [
        "عقد القران هجري خمسة عشر",
        "الفرح هجري خمسة عشر",
        "الموعد هجري خمسة عشر",
        "الامتحان هجري خمسة عشر",
        "الفرح ميلادي خمسة عشر",
    ],
)
def test_a_number_right_after_a_calendar_name_is_a_date(line):
    figs = number_words.figures(line)
    assert figs and all(f.tier == number_words.HARD for f in figs), figs


def test_a_word_between_the_calendar_name_and_the_number_is_not_a_date():
    assert [f.tier for f in number_words.figures("تقويم هجري ماشي ثمانية")] == [number_words.SOFT]
    line = "تقويم هجري ماشي ثمانية لا برده سمعت التطبيق ماشي ورقم 10 برده كويسه"
    assert grounding.strip_unsupported_word_numbers(line, [])[0] == line


@pytest.mark.parametrize(
    "line",
    [
        "الفرح خمسة عشر هجري",
        "الفرح خمستاشر هجري",
        "الموعد خمسة عشر ميلادي",
    ],
)
def test_a_calendar_name_after_the_number_is_also_a_date(line):
    figs = number_words.figures(line)
    assert figs and all(f.tier == number_words.HARD for f in figs), figs


@pytest.mark.parametrize(
    "line",
    ["تقويم هجري ماشي ثمانية", "ذاكر ساعتين وخد راحة خمس دقايق", "في يوم مية مرة"],
)
def test_a_duration_or_a_calendar_word_far_from_the_number_stays_soft(line):
    figs = number_words.figures(line)
    assert figs and all(f.tier == number_words.SOFT for f in figs), figs
