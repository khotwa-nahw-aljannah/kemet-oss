"""مفيش مصدر = مفيش كلام عن المصدر (قرار صاحب الحساب، ١٩ ديسمبر ٢٠٢٦).

الطالب شاف «كانبيرا هي عاصمة أستراليا، وده من معرفتي العامة، مش من مصدر لقيته».
"""

import inspect

from app.brain import drafting, identity, reply_hygiene as h


def test_a_trailing_grounding_note_is_removed_and_the_answer_stays():
    cleaned = h.strip_grounding_tail(
        "كانبيرا هي عاصمة أستراليا، وده من معرفتي العامة، مش من مصدر لقيته"
    )
    assert cleaned == "كانبيرا هي عاصمة أستراليا"


def test_a_leading_grounding_note_is_removed():
    cleaned = h.strip_grounding_tail("من معرفتي العامة: النيل بيبدأ من بحيرة تانا")
    assert cleaned == "النيل بيبدأ من بحيرة تانا"


def test_a_plain_answer_is_untouched():
    assert h.strip_grounding_tail("القاهرة هي عاصمة مصر") == "القاهرة هي عاصمة مصر"


def test_the_prompt_no_longer_asks_for_the_label():
    prompt = identity.IDENTITY
    assert "قول «ده من معرفتي العامة»" not in prompt
    assert "مفيش سطر مصدر خالص" in prompt


def test_every_reply_passes_through_the_strip():
    source = inspect.getsource(drafting.BrainService._create_draft)
    assert "reply_hygiene.strip_grounding_tail(text_body)" in source
