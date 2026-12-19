"""Batch 57: the verb form of a costly topic, and a docstring that was stale.

«أعمل إيه عشان أحج؟» is a pilgrimage question, and the marker «حج» never saw it:
the verb carries a present-tense letter in front. «احج» is a verb marker now,
matched with one of أ/ن/ت/ي/ه in front and nothing but a non-letter behind, so
«احجز» and «حجز» stay out. «أ» folds to «ا», so «أحج» is the marker itself.

The same reading found «وضوء» never matched «أتوضأ», because the verb is
«اتوضا» and the noun is «وضوء». «توضا» is a verb marker now, on the same rule,
which covers «أتوضأ» و«يتوضأ» و«فليتوضأ».

The first line of the match_normalise docstring still said it drops ؤ and ئ,
which was the 56b behaviour and not what the code does any more.
"""

import pytest

from app.brain import sourcing
from app.brain.drafting import _names_a_costly_topic, _purely_advice_or_definition


# Red on batch 56c, green here: these are the sentences the verb markers win.
# «هحج بكرة أعمل إيه؟» carries no «السنة», so nothing but the verb rule can make it
# costly: the present-tense letter in front of «حج» is what does it.
VERB_FORMS = (
    "أعمل إيه عشان أحج؟",
    "هاحج المرة الجاية إن شاء الله",
    "هحج بكرة أعمل إيه؟",
    "نحج بكرة ولا لأ؟",
    "أتوضأ إزاي؟",
)

# Green on both trees: «السنة» is a marker on its own, so these two were costly
# before the verb markers existed. Kept as guards, not as evidence.
ALREADY_COSTLY = (
    "هحج السنة دي إن شاء الله",
    "نحج السنة دي",
)

STILL_OUT = (
    "يعني إيه احجز تذكرة؟",
    "احجزلي تذكرة بكرة",
    "عندي حجز بكرة",
    "محجوز",
    "حجاز",
    "الحجة",
    "الحجج",
)

STILL_IN = (
    "يعني إيه الوضوء؟",
    "إيه معنى الحج في الإسلام؟",
)


@pytest.mark.parametrize("text", VERB_FORMS)
def test_the_verb_form_is_a_costly_topic(text):
    assert _names_a_costly_topic(text) is True, text


@pytest.mark.parametrize("text", VERB_FORMS)
def test_the_verb_form_keeps_its_search(text):
    assert _purely_advice_or_definition(text) is False, text


@pytest.mark.parametrize("text", ALREADY_COSTLY)
def test_the_short_verb_form_was_already_costly(text):
    assert _names_a_costly_topic(text) is True, text


@pytest.mark.parametrize("text", STILL_OUT)
def test_the_booking_word_stays_out(text):
    assert _names_a_costly_topic(text) is False, text


@pytest.mark.parametrize("text", STILL_IN)
def test_the_nouns_still_hold(text):
    assert _names_a_costly_topic(text) is True, text


def test_the_ablution_verb_inside_a_hadith_counts():
    # The one verdict this batch moves on his own 1,882 messages: the post that
    # quotes «فليتوضأ». It keeps a search that was optional before.
    assert _names_a_costly_topic("إذا غضب أحدكم فليتوضأ") is True


def test_the_docstring_describes_the_code():
    doc = (sourcing.match_normalise.__doc__ or "").lower()
    assert "drop" not in doc
    assert "ي" in doc
