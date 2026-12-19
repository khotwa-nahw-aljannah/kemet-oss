"""Batch 58b: the count gate reads a count, not any figure.

Batch 58 put a word-figure reader on the count gate, and a price sentence
started answering a count question: «عندي كام قناة؟» + «الاشتراك مية وعشرين
في الشهر.» went from False on 57b to True on 58. The gate now asks whether
the sentence carries a count, which is what the question asked for.
"""

import pytest

from app.brain import claim_ledger


COUNT_QUESTIONS = (
    "عندي كام قناة؟",
    "عدد القنوات كام؟",
    "كام قناة فيه؟",
)

PRICES = (
    "الاشتراك مية وعشرين في الشهر.",
    "الاشتراك مية وعشرين جنيه في الشهر.",
    "بيتكلف مية وعشرين في الشهر.",
)

COUNTS = (
    "الباقة فيها مية وعشرين قناة.",
    "الباقة فيها 120 قناة.",
    "فيها 5 مستخدمين.",
)


@pytest.mark.parametrize("question", COUNT_QUESTIONS)
@pytest.mark.parametrize("text", PRICES)
def test_a_price_does_not_answer_a_count_question(text, question):
    assert claim_ledger._answers_the_question(text, question) is False, (text, question)


@pytest.mark.parametrize("question", COUNT_QUESTIONS)
@pytest.mark.parametrize("text", COUNTS)
def test_a_real_count_still_answers(text, question):
    assert claim_ledger._answers_the_question(text, question) is True, (text, question)
