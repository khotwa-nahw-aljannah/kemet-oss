"""طلب مستحيل: كشف وبديل صريح."""
from app.brain import capability_limits as limits


def test_sending_a_message_to_someone_is_flagged_as_impossible():
    hint = limits.hint_for("ابعت واتساب لأحمد وقوله إني جاي")

    assert "بره إمكاناتي" in hint and "البديل" in hint


def test_paying_is_flagged():
    assert limits.impossible_request("ادفع الفاتورة") == "دفع أو شراء"


def test_a_normal_study_request_is_not_impossible():
    assert limits.hint_for("اشرح درس الطهارة") == ""


def test_the_kind_is_reported_for_the_log():
    assert limits.impossible_request("كلمني صوت") == "مكالمة صوتية"
