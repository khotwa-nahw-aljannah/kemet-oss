from fractions import Fraction

import pytest

from kemet_ext import mathcheck as m


def test_arabic_digits_and_fraction_are_read():
    assert m.parse_value("٣/٤")["value"] == Fraction(3, 4)
    assert m.parse_value("٠٫٧٥")["value"] == Fraction(3, 4)
    assert m.parse_value("1 1/2")["value"] == Fraction(3, 2)


def test_percent_counts_as_its_value():
    assert m.parse_value("٢٥٪")["value"] == Fraction(1, 4)


def test_two_writings_of_the_same_number_both_pass():
    out = m.numeric_form("6/8", "0.75")
    assert out["equal"] is True and "صيغة مختلفة" in out["verdict"]


def test_different_numbers_fail():
    assert m.numeric_form("0.8", "0.75")["equal"] is False


def test_value_and_unit_are_scored_separately():
    out = m.unit_score("٩.٨ م/ث", "9.8", "m/s")
    assert out["value_ok"] and out["unit_ok"] and out["score"] == out["of"]


def test_right_number_without_unit_loses_only_the_unit_weight():
    out = m.unit_score("9.8", "9.8", "m/s")
    assert out["value_ok"] is True and out["unit_ok"] is False
    assert out["score"] == 1.0 and out["of"] == 1.25
    assert "الوحدة ناقصة" in out["verdict"]


def test_wrong_unit_is_named():
    out = m.unit_score("9.8 كم", "9.8", "m/s")
    assert out["unit_ok"] is False and "كم" in out["verdict"]


def test_rounding_within_the_asked_place_is_accepted():
    out = m.rounding_check("3.14", "3.14159", "قرّب لأقرب خانتين عشريتين")
    assert out["close"] is True and out["kind"] == "rounding"


def test_a_real_difference_is_not_called_rounding():
    out = m.rounding_check("3.41", "3.14159", "قرّب لأقرب خانتين عشريتين")
    assert out["close"] is False and out["kind"] == "error"
    assert "خطأ مش تقريب" in out["verdict"]


def test_no_rounding_request_means_exact():
    assert m.rounding_check("3.14", "3.14159", "احسب المساحة")["close"] is False


def test_significant_figures_rule_uses_the_magnitude():
    out = m.rounding_check("0.00314", "0.00314159", "٣ أرقام معنوية")
    assert out["close"] is True and out["tol"] > 0


def test_sign_flip_is_a_value_error_not_formatting():
    out = m.sign_audit("x-3", "3-x")
    assert out["sign_flip"] is True and "مش في الشكل" in out["verdict"]


def test_reordered_terms_are_not_deducted():
    out = m.terms_equivalent("3+2x", "2x+3")
    assert out["equal"] is True and out["reordered"] is True


def test_expanded_and_factored_forms_are_equivalent():
    assert m.equivalent_answer("x^2-1", "(x-1)(x+1)")["equal"] is True
    assert m.equivalent_answer("2(x+1)", "2x+1")["equal"] is False


def test_an_extraneous_solution_is_rejected():
    out = m.domain_check("1/(x-2)", ["2", "3"])
    assert [r["value"] for r in out["rejected"]] == ["2"]
    assert [r["value"] for r in out["accepted"]] == ["3"]


def test_a_square_root_domain_excludes_the_negative_side():
    out = m.domain_check("√(x-1)", ["0", "4"])
    assert [r["value"] for r in out["rejected"]] == ["0"]


def test_an_unreadable_formula_asks_for_human_review():
    out = m.equivalent_answer("2 sin x", "2x")
    assert out["known"] is False and "مراجعة بشرية" in out["verdict"]


def test_a_carried_error_is_not_penalised_twice():
    steps = [
        {"written": "4", "expected": "4"},
        {"written": "8", "expected": "9"},
        {"written": "8", "expected": "10"},
    ]
    out = m.grade_steps(steps)
    assert out["first_bad"] == 1 and out["propagated"] == [2]
    assert out["score"] == 2.0 and out["of"] == 3.0
    assert "متخصمتش مرتين" in out["verdict"]


def test_a_second_independent_error_is_penalised():
    steps = [
        {"written": "8", "expected": "9"},
        {"written": "20", "expected": "21"},
    ]
    out = m.grade_steps(steps)
    assert out["score"] == 0.0 and out["propagated"] == []


def test_clean_steps_score_full():
    out = m.grade_steps([{"written": "4", "expected": "4"}, {"written": "8", "expected": "8"}])
    assert out["score"] == out["of"] and out["verdict"] == "كل الخطوات صح"


def test_first_deviation_names_the_step():
    out = m.first_deviation([{"written": "1", "expected": "1"}, {"written": "5", "expected": "6"}])
    assert out["index"] == 1 and out["label"] == "الخطوة 2"


def test_right_result_with_a_broken_path_keeps_the_result_mark():
    out = m.grade_result_and_path(True, False)
    assert out["score"] == 2.0 and out["of"] == 3.0
    assert "درجة الطريق ناقصة" in out["verdict"]


def test_one_slip_at_the_end_is_not_the_whole_solution():
    out = m.grade_result_and_path(False, True)
    assert out["score"] == 1.0 and "غلطة حسابية في الآخر" in out["verdict"]


def test_one_root_cause_is_deducted_once():
    out = m.penalize_once([
        {"step": 2, "cause": "sign"},
        {"step": 3, "cause": "sign"},
        {"step": 4, "cause": "unit"},
    ])
    assert out["total"] == 2.0 and out["repeats_skipped"] == 1
    assert "متخصمش تاني" in out["verdict"]
