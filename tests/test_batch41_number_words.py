"""Batch 41: number words read as one grammar, two tiers, and a note that can
never stand alone.

Evidence note: scripted model, search stubbed to return nothing. The reader is
checked on its own and through the whole reply path.
"""

import pytest

from app.brain import claim_ledger, grounding, number_words

NOTE = claim_ledger.GENERAL_KNOWLEDGE_NOTE


def _values(text):
    return [figure.value for figure in number_words.figures(text)]


def _tiers(text):
    return [(f.value, f.tier) for f in number_words.figures(text)]


@pytest.mark.parametrize(
    "text,value",
    [
        ("مية ألف", 100000),
        ("مية الف وخمسمية", 100500),
        ("تلات مية", 300),
        ("ثلاثمائة وخمسة وعشرين", 325),
        ("ألفين وخمسة وعشرين", 2025),
        ("خمسة وعشرين", 25),
        ("ثلاثة عشر", 13),
        ("أربعة عشر", 14),
        ("حداشر", 11),
        ("ميتين", 200),
        ("تسعمية وتسعة وتسعين", 999),
        ("تلاتة الاف وخمسمية", 3500),
        ("تلات تلاف", 3000),
        ("عشرين مليون", 20000000),
        ("مليونين", 2000000),
        ("مليار", 10**9),
        ("ألف مليون", 10**9),
        ("تريليون", 10**12),
        ("نص مليون", 500000),
        ("تلت مليون", 333333),
        ("ربع مليون", 250000),
        ("مليون ونص", 1500000),
    ],
)
def test_a_number_phrase_is_composed_not_added(text, value):
    assert _values(text) == [value]


@pytest.mark.parametrize(
    "text",
    [
        "ألف شكر", "مليون مرة", "مية في المية", "ألف سلامة", "ألف مبروك",
        "نص ساعة", "ربع الطلاب", "واحد صاحبي", "ست البيت",
        "الاسبوع اللي فات", "امبارح", "بكرة", "يوم الاتنين",
        "ارتفعت النسبة بالميه", "زادت فالميه", "الميه بتغلي",
    ],
)
def test_idioms_relative_time_and_percent_spellings_are_no_figure(text):
    assert _values(text) == []


def test_one_number_phrase_is_one_figure_never_two_readings():
    for text in ("مية وخمسين جنيه", "الاشتراك مية وخمسين جنيه في الشهر", "مليون واحد"):
        found = number_words.figures(text)
        spans = sorted((f.start, f.end) for f in found)
        assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), spans
    assert _values("مية وخمسين جنيه") == [150]
    assert _values("القاهرة فيها عشرين مليون واحد") == [20000000]


def test_tiers_follow_what_a_student_could_act_on():
    hard = [
        "أمازون بتدفع مية الف جنيه",
        "الباقة فيها مية وعشرين",
        "الاشتراك مية وعشرين بالشهر",
        "امتحانك بعد تلاتاشر يوم",
        "النتيجة هتطلع بعد تلات ايام",
        "الدرجة النهائية مية",
        "الرقم اللي في الصفحة عشرين",
        "الكتاب فيه مية وعشرين صفحة",
        "قرأت ألفين صفحة",
        "الامتحان في سنة الفين وستة وعشرين",
        "الباقة فيها تلاتين قناة",
    ]
    soft = [
        "مصر فيها تسعين مليون",
        "عنده تلات اولاد",
        "في خمس خطوات للمذاكرة",
        "عندي تلات اسئلة",
        "اتنين زائد تلاتة بخمسة",
        "نتفليكس عندها تلاتين مليون مشترك",
        "مصر للطيران بتسافر ستين دوله",
    ]
    for text in hard:
        assert all(tier == number_words.HARD for _v, tier in _tiers(text)), text
        assert _tiers(text), text
    for text in soft:
        assert _tiers(text) and all(t == number_words.SOFT for _v, t in _tiers(text)), text


def test_a_year_is_a_year_only_when_no_counted_noun_follows():
    reasons = {f.reason for f in number_words.figures("قرأت ألفين صفحة")}
    assert reasons == {"reference"}
    reasons = {f.reason for f in number_words.figures("الامتحان في الفين وستة وعشرين")}
    assert reasons == {"year"}


def test_the_note_cannot_be_added_to_nothing_or_to_a_changed_answer():
    answer = "السرعة هي معدل تغير المكان."
    assert claim_ledger.attach_general_note(answer, answer) == f"{answer} {NOTE}"
    assert claim_ledger.attach_general_note("", answer) == grounding.HONEST_UNCERTAIN
    assert claim_ledger.attach_general_note("   ", answer) == grounding.HONEST_UNCERTAIN
    assert claim_ledger.attach_general_note(answer, None) == answer
    assert claim_ledger.attach_general_note(answer, "") == answer
    assert claim_ledger.attach_general_note("شيء تاني.", answer) == "شيء تاني."
    assert claim_ledger.attach_general_note(f"{answer} {NOTE}", answer).count(NOTE) == 1
    assert claim_ledger.detach_general_note(NOTE) == (grounding.HONEST_UNCERTAIN, None)
    assert claim_ledger.detach_general_note(f"{answer} {NOTE}") == (answer, answer)
    assert claim_ledger.detach_general_note(answer) == (answer, None)


@pytest.mark.parametrize(
    "text,value",
    [
        ("أحد عشر", 11), ("احدعشر", 11), ("حداشر", 11), ("احداشر", 11),
        ("اثنا عشر", 12), ("اتنا عشر", 12), ("اثناعشر", 12), ("اتناشر", 12),
        ("ثلاثة عشر", 13), ("تلاتاشر", 13),
        ("خمسة وعشرين", 25),
    ],
)
def test_the_spaced_and_joined_teens_land_on_one_figure(text, value):
    assert _values(text) == [value]


def test_a_spaced_teen_head_alone_is_not_a_number():
    assert _values("احد الطلاب جه") == []


def test_a_dual_count_stays_with_the_old_reader_and_is_one_figure():
    from app.brain import sourcing

    assert len(sourcing.word_counts("الباقة فيها قناتين")) == 1
    assert _values("الباقة فيها قناتين") == []


def test_the_old_word_counts_reader_is_untouched():
    from app.brain import sourcing

    assert sourcing.word_counts("فيها مية وعشرين قناة") == {("120", "قناه")}
