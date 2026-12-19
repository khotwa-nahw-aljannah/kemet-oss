"""مراجع غموض الطلب: أفعال حقيقية، وسطر نظام بس عند الغموض."""
import pytest

from app.brain import request_clarity as clarity


def test_a_single_clear_action_gets_no_hint():
    assert clarity.hint_for("احسب 12*8+5") == ""
    assert clarity.hint_for("أعرب: الطالبُ مجتهدٌ") == ""


def test_two_actions_in_one_question_produce_a_split_hint():
    hint = clarity.hint_for("اشرح الفرق بين التشبيه والاستعارة وأثبت أيهم أبلغ")

    assert "أكتر من مطلوب" in hint
    assert "تفسير" in hint and "إثبات" in hint


def test_an_action_without_its_object_asks_for_it_first():
    hint = clarity.hint_for("احسب")

    assert "حساب" in hint and "اسأل الطالب" in hint


def test_a_comparison_without_two_sides_is_flagged():
    info = clarity.analyse("قارن بين")

    assert info["ambiguous"] is True and "مقارنة" in info["missing"]


def test_the_actions_are_reported_in_the_order_they_appear():
    info = clarity.analyse("أثبت القانون وبعدها اشرح الخطوات")

    assert info["actions"] == ["إثبات", "تفسير"]


def test_an_empty_question_is_refused():
    with pytest.raises(clarity.ClarityError):
        clarity.analyse("   ")
