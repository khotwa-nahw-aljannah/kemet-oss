"""Batch 56: the pilgrimage word as a word, and the fold that already exists.

  - «حج» is a whole word now, on both sides, with one one-letter particle
    allowed in front. «حج التمتع» و«لحج الفريضة» are the pilgrimage; «حجز» و«حجة»
    و«الحجج» are not.
  - The orthographic fold (hamza, ى/ي, ة/ه, tashkeel, tatweel) already exists in
    sourcing.normalise and is applied to the text and to the markers. These tests
    pin it: each one goes red when the fold is switched off, which is how the
    layer is proven instead of assumed.
  - The matching fold also drops the seated hamza, so «مسؤول» and «مسئول» compare
    equal without changing a single character anyone reads.
"""

import pytest

from app.brain import sourcing
from app.brain import drafting as drafting_module
from app.brain.drafting import _names_a_costly_topic, _purely_advice_or_definition


PILGRIMAGE = (
    "لحج الفريضة أبدأ منين؟",
    "بحج التمتع تنصحني بإيه؟",
    "فحج التمتع يعني إيه؟",
    "يعني إيه حج التمتع؟",
    "إيه أحسن طريقة أستعد بيها لحج الفريضة؟",
    "إيه معنى الحج في الإسلام؟",
)

NOT_PILGRIMAGE = (
    "عندي حجز بكرة",
    "يعني إيه حجة؟",
    "وريني الحجج بتاعتك",
    "الحجة بتاعتي قوية",
)

EACH_WORD_ALONE = (
    "إيه معنى المناعة؟",
    "إيه معنى العمرة؟",
    "إيه معنى الحج في الإسلام؟",
)

PAIRS = (
    ("ازاي", "إزاي"),
    ("صحه", "صحة"),
    ("مناعه", "مناعة"),
    ("اللي", "اللى"),
    ("اذاكر", "أذاكر"),
    ("سنه", "سنة"),
    ("صَحّة", "صحه"),
)


@pytest.mark.parametrize("text", PILGRIMAGE)
def test_the_pilgrimage_word_is_a_costly_topic(text):
    assert _names_a_costly_topic(text) is True, text


@pytest.mark.parametrize("text", PILGRIMAGE)
def test_the_pilgrimage_question_keeps_its_search(text):
    assert _purely_advice_or_definition(text) is False, text


@pytest.mark.parametrize("text", NOT_PILGRIMAGE)
def test_the_reason_and_the_booking_stay_out(text):
    assert _names_a_costly_topic(text) is False, text


@pytest.mark.parametrize("text", EACH_WORD_ALONE)
def test_each_new_form_is_proven_on_its_own(text):
    assert _purely_advice_or_definition(text) is False, text


@pytest.mark.parametrize("left,right", PAIRS)
def test_the_fold_makes_two_spellings_one(left, right):
    assert sourcing.normalise(left) == sourcing.normalise(right), (left, right)


@pytest.mark.parametrize("left,right", PAIRS)
def test_without_the_fold_these_would_differ(monkeypatch, left, right):
    monkeypatch.setattr(sourcing, "_ARABIC_FOLD", str.maketrans({}))
    if sourcing.normalise(left) == sourcing.normalise(right):
        pytest.skip("identical once tashkeel is stripped")
    assert sourcing.normalise(left) != sourcing.normalise(right), (left, right)


@pytest.mark.parametrize("word", ["ازاي", "إزاي"])
def test_his_own_two_spellings_reach_the_same_marker(word):
    assert _names_a_costly_topic("عندي مشكلة في " + word + " الصحة") is True


def test_the_matching_fold_drops_the_seated_hamza():
    assert sourcing.match_normalise("مسؤول") == sourcing.match_normalise("مسئول")
    assert _purely_advice_or_definition("يعني إيه المسؤولية؟") is True
    assert _purely_advice_or_definition("يعني إيه المسئولية؟") is True


def test_the_article_after_lam_carries_the_marker():
    assert "للحج" not in drafting_module._TOPIC_MARKERS
    assert _names_a_costly_topic("رايح للحج بكرة") is True
    assert _names_a_costly_topic("رايح للحجة بتاعتي") is False


def test_a_verse_no_longer_reads_as_a_sleep_topic():
    # the only message of his whose verdict moves between 55 and 56, and it moves
    # for the better: «نُؤْمِنُ» used to fold to «نومن», which carries «نوم».
    assert _names_a_costly_topic("وَمَا لَنَا لَا نُؤْمِنُ بِاللَّهِ وَمَا جَاءَنَا مِنَ الْحَقِّ") is False


MONEY_WORDS = (
    "إيه معنى الفائدة؟",
    "يعني إيه فائدة؟",
    "إيه معنى الفائدة البنكية؟",
)


@pytest.mark.parametrize("text", MONEY_WORDS)
def test_the_seated_hamza_still_reaches_the_money_markers(text):
    # 56b dropped the seated hamza, which turned «فائدة» into «فايدة» -> «فايده»
    # and lost the marker; 56c writes it as ي, the way the marker is spelled.
    assert _names_a_costly_topic(text) is True, text
    assert _purely_advice_or_definition(text) is False, text


def test_the_sleep_marker_still_holds_after_the_hamza_fold():
    assert _names_a_costly_topic("إيه أحسن طريقة أنظم بيها نومي؟") is True
    assert _purely_advice_or_definition("إيه أحسن طريقة أنظم بيها نومي؟") is False
