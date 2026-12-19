"""كاشف الهلوسة: نسبة الكلام لجهة من غير مصدر بتتشطب، والرد نفسه مايتحذفش."""

from app.api import _chat_reply_correction
from app.brain import hallucination


def test_an_unsourced_attribution_is_detected():
    reply = "حسب منظمة الصحة العالمية، الماء مهم."

    assert hallucination.attributions(reply) == ["حسب منظمة الصحة العالمية"]


def test_several_attributions_are_reported_once_each():
    reply = "وفق دراسة حديثة كذا، وقالت الوزارة كذا."

    found = hallucination.attributions(reply)

    assert len(found) == len(set(found))
    assert any("دراسة" in item for item in found)
    assert any("الوزارة" in item for item in found)


def test_a_plain_answer_has_no_attribution():
    assert hallucination.attributions("الرابطة التساهمية مشاركة إلكترونات.") == []


def test_the_correction_strikes_the_phrase_and_keeps_the_text():
    reply = "حسب منظمة الصحة العالمية، الماء مهم لجسمك."

    correction = _chat_reply_correction(reply, "الماء مهم؟")

    assert correction is not None
    assert "الماء مهم لجسمك" in correction["text"]
    assert correction["struck"] == ["حسب منظمة الصحة العالمية"]
    assert correction["note"] == hallucination.NOTE


def test_an_unsourced_figure_still_wins_the_correction():
    correction = _chat_reply_correction("الاشتراك ٤٩٩ جنيه في الشهر.", "بكام؟")

    assert correction is not None
    assert "٤٩٩" not in correction["text"]
    assert "الرقم" in correction["note"]


def test_a_clean_reply_needs_no_correction():
    assert _chat_reply_correction("خد نفس عميق وابدأ بأول سؤال.", "أعمل ايه؟") is None
