"""جدول الحقائق الثابتة: إجابة حتمية، من غير موديل ومن غير وسم (١٩ ديسمبر ٢٠٢٦)."""

import inspect

from app.brain import drafting, stable_facts


def test_a_capital_comes_from_the_table():
    assert stable_facts.lookup("عاصمة كندا ايه؟") == "عاصمة كندا هي أوتاوا."
    assert stable_facts.lookup("إيه عاصمة أستراليا؟") == "عاصمة أستراليا هي كانبيرا."
    assert stable_facts.lookup("عاصمة فرنسا ايه؟") == "عاصمة فرنسا هي باريس."


def test_fixed_world_facts_come_from_the_table():
    assert "٧" in stable_facts.lookup("كم عدد قارات العالم؟")
    assert "الفاتيكان" in stable_facts.lookup("إيه أصغر دولة في العالم؟")
    assert "البحر الأحمر" in stable_facts.lookup("إيه البحر اللي بين مصر والسعودية؟")


def test_a_question_outside_the_table_is_left_to_the_model():
    assert stable_facts.lookup("إيه أسرع طريقة أذاكر بيها رياضة؟") is None
    assert stable_facts.lookup("اشرح الرابطة التساهمية") is None


def test_the_answer_is_the_same_every_time():
    first = stable_facts.lookup("عاصمة كندا ايه؟")
    for _ in range(5):
        assert stable_facts.lookup("عاصمة كندا ايه؟") == first


def test_the_table_is_consulted_before_the_model():
    source = inspect.getsource(drafting.BrainService._ask)
    assert "stable_facts.lookup(inbound_text)" in source


def test_the_table_covers_the_world_not_a_handful():
    assert len(stable_facts.CAPITALS) >= 190


def test_rows_with_a_disputed_capital_stay_out():
    # قاعدة الوالد: اللي مش متأكد منه ١٠٠٪ مايدخلش.
    assert "بوليفيا" not in stable_facts.CAPITALS
    assert "سريلانكا" not in stable_facts.CAPITALS


def test_a_renamed_capital_is_current():
    assert stable_facts.CAPITALS["كازاخستان"] == "أستانا"


def test_the_world_facts_answer_the_disputed_ones_plainly():
    river = stable_facts.lookup("أطول نهر في العالم؟")
    assert "النيل" in river and "الأمازون" in river
    assert "إيفرست" in stable_facts.lookup("أعلى جبل في العالم؟")
    assert "الصحراء الكبرى" in stable_facts.lookup("أكبر صحراء في العالم؟")
