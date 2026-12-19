"""A recall question with nothing behind it is answered honestly."""

from app.brain.drafting import (
    MEMORY_NOTHING_LINE,
    BrainService,
    _asks_to_recall,
)


def _guard(question, memories=(), history=()):
    service = BrainService.__new__(BrainService)
    return service._recall_guard(
        question=question, inbound_text=question,
        memories=list(memories), history=list(history),
    )


def test_a_recall_question_is_recognised():
    assert _asks_to_recall("امبارح قلتلى حاجه عن المذاكره افتكرها؟") is True
    assert _asks_to_recall("انت فاكر اسمي؟") is True
    assert _asks_to_recall("سعر الدولار النهاردة كام؟") is False


def test_with_nothing_behind_it_the_answer_is_honest():
    assert _guard("امبارح قلتلى حاجه عن المذاكره افتكرها؟") == MEMORY_NOTHING_LINE


def test_a_real_memory_is_not_blocked():
    assert _guard("امبارح قلتلى حاجه عن المذاكره افتكرها؟",
                  memories=[{"content": "قال إن النحو ضعيف"}]) is None


def test_a_previous_turn_is_not_blocked():
    assert _guard("امبارح قلتلى حاجه عن المذاكره افتكرها؟",
                  history=[{"direction": "inbound", "text": "انا ضعيف في النحو"}]) is None


def test_an_ordinary_question_is_untouched():
    assert _guard("سعر الدولار النهاردة كام؟") is None


def test_the_honest_line_claims_no_memory():
    assert "هفتكرها" in MEMORY_NOTHING_LINE
    assert "مفيش" in MEMORY_NOTHING_LINE
