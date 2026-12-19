"""مراجع التحقق: مفيش ادعاء مراجعة من غير مراجعة."""
from app.brain import verification_guard as guard


def test_a_claim_with_no_second_pass_is_flagged():
    note = guard.honest_note("راجعت الرد تاني وأتأكدت من الأرقام.", verified_passes=0)

    assert "مفيش مراجعة تانية" in note


def test_a_claim_after_a_real_pass_is_silent():
    assert guard.honest_note("راجعت الرد تاني.", verified_passes=1) == ""


def test_a_reply_without_a_claim_is_silent():
    assert guard.honest_note("الطالب مجتهد.", verified_passes=0) == ""


def test_the_claim_detector_sees_the_common_words():
    assert guard.claims_verification("تحققت من المعادلة") is True
    assert guard.claims_verification("ده جوابي") is False
