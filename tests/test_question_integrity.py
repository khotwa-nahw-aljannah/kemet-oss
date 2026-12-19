from kemet_ext import question_integrity as Q


def test_two_demand_verbs_in_one_stem_are_flagged():
    out = Q.multi_demands("اذكر شروط الوضوء وعلل تقديم المضمضة")
    assert out["ok"] is False and out["count"] == 2


def test_one_demand_verb_passes():
    assert Q.multi_demands("اذكر شروط الوضوء")["ok"] is True


def test_no_demand_verb_is_reported_as_none():
    assert Q.multi_demands("الوضوء شرط للصلاة")["count"] == 0


def test_a_verb_inside_another_word_is_not_a_demand():
    assert Q.multi_demands("الاستنتاج من النص")["count"] == 0


def test_overlapping_choices_need_a_decision():
    out = Q.choice_independence([
        "يجوز التيمم عند فقد الماء والسفر الطويل",
        "يجوز التيمم عند فقد الماء والمرض الشديد",
    ])
    assert out["ok"] is False and out["needs_decision"] is True


def test_independent_choices_pass():
    out = Q.choice_independence(["الوضوء واجب", "التيمم بديل", "الغسل سنة"])
    assert out["ok"] is True


def test_an_empty_choice_is_refused():
    assert Q.choice_independence(["أ", ""])["ok"] is False


def test_one_choice_is_not_multiple_choice():
    assert Q.choice_independence(["أ"])["ok"] is False


def test_a_long_essay_without_scope_fields_is_blocked():
    out = Q.essay_scope({"type": "مقالي", "stem": "اشرح " + "أحكام الطهارة " * 20})
    assert out["ok"] is False and out["blocked"] is True


def test_a_long_essay_with_scope_fields_passes():
    out = Q.essay_scope({"type": "مقالي", "stem": "اشرح " + "أحكام الطهارة " * 20,
                         "answer_bounds": "١٠ أسطر", "expected_items": 4,
                         "source_scope": "ص ٢٠–٢٥"})
    assert out["ok"] is True


def test_a_short_question_needs_no_scope_fields():
    assert Q.essay_scope({"type": "مقالي", "stem": "عرّف الوضوء"})["ok"] is True


def test_a_given_without_a_source_position_is_refused():
    out = Q.assumption_check([{"text": "السرعة ٥ م/ث"}], [{"id": "s1"}])
    assert out["ok"] is False


def test_a_given_bound_to_a_source_passes():
    out = Q.assumption_check([{"text": "السرعة ٥", "source_id": "s1"}], [{"id": "s1"}])
    assert out["ok"] is True


def test_an_unapproved_term_raises_a_warning():
    out = Q.term_consistency({"stem": "ما حكم المسح على الخفين"},
                             {"المسح على الخفين": "المسح على الخفين"})
    assert out["ok"] is True
    out2 = Q.term_consistency({"stem": "ما حكم المسح على الجوربين"},
                              {"المسح على الخفين": "المسح على الخفين"})
    assert out2["ok"] is True


def test_a_documented_alias_is_not_flagged():
    out = Q.term_consistency({"stem": "المسح على الجوربين",
                              "documented_aliases": ["المسح على الجوربين"]},
                             {"المسح على الخفين": "المسح على الخفين"})
    assert out["ok"] is True


def test_a_wrong_unit_for_the_quantity_is_refused():
    assert Q.physics_units("سرعة", "N")["ok"] is False


def test_the_right_unit_passes():
    assert Q.physics_units("سرعة", "m/s")["ok"] is True


def test_a_missing_unit_is_refused():
    assert Q.physics_units("قوة", "")["ok"] is False


def test_an_unknown_quantity_kind_is_refused():
    assert Q.physics_units("لون", "N")["ok"] is False


def test_a_matching_number_passes():
    assert Q.numeric_consistency(9.8, 9.8)["ok"] is True


def test_a_number_outside_the_tolerance_is_flagged():
    assert Q.numeric_consistency(9.8, 12.0)["ok"] is False


def test_a_non_numeric_answer_is_flagged():
    assert Q.numeric_consistency("x", 5)["ok"] is False


def test_a_hidden_condition_missing_from_the_stem_is_reported():
    out = Q.hidden_conditions("سقوط حر", "يسقط جسم من ارتفاع ٢٠ متر")
    assert out["ok"] is False and "إهمال مقاومة الهواء" in out["missing"]


def test_a_hidden_condition_declared_in_the_stem_passes():
    out = Q.hidden_conditions("سقوط حر", "يسقط جسم بإهمال مقاومة الهواء من ارتفاع ٢٠ متر")
    assert out["ok"] is True


def test_a_condition_taken_from_source_assumptions_passes():
    out = Q.hidden_conditions("سقوط حر", "يسقط جسم", ["إهمال مقاومة الهواء"])
    assert out["ok"] is True


def test_equation_normalization_unifies_signs_and_spaces():
    a = Q.normalize_equation("F = m × a")["normalized"]
    b = Q.normalize_equation("F=m*a")["normalized"]
    assert a == b


def test_an_empty_equation_is_refused():
    assert Q.normalize_equation("")["ok"] is False


def test_a_mismatched_equation_between_question_and_answer_is_flagged():
    assert Q.equation_match("v = u + at", "v = u − at")["ok"] is False


def test_a_matching_equation_passes():
    assert Q.equation_match("F = m a", "F=m*a")["ok"] is True


def test_an_equation_that_differs_from_the_reference_is_flagged():
    out = Q.equation_match("E = mc^2", "E = mc^2", "E = mc^3")
    assert out["ok"] is False


def test_fewer_equations_than_unknowns_has_no_unique_solution():
    assert Q.solvability(3, 2)["state"] == "ناقص"


def test_equal_equations_and_unknowns_give_a_unique_solution():
    assert Q.solvability(2, 2)["ok"] is True


def test_more_equations_than_unknowns_may_be_inconsistent():
    assert Q.solvability(2, 3)["state"] == "زائد"


def test_a_constraint_counts_toward_solvability():
    assert Q.solvability(3, 2, constraints=1)["ok"] is True


def test_a_balanced_water_equation_passes():
    assert Q.chemistry_balance(["H2", "O2"], ["H2O"])["ok"] is False
    assert Q.chemistry_balance(["H4", "O2"], ["H2O", "H2O"])["ok"] is True


def test_an_unbalanced_equation_names_the_element():
    out = Q.chemistry_balance(["CH4", "O2"], ["CO2", "H2O"])
    assert out["ok"] is False and "H" in out["diff"]


def test_a_balanced_combustion_passes():
    out = Q.chemistry_balance(["CH4", "O2", "O2"], ["CO2", "H2O", "H2O"])
    assert out["ok"] is True


def test_parentheses_in_a_formula_are_multiplied():
    assert Q.parse_formula("Ca(OH)2")["atoms"] == {"Ca": 1, "O": 2, "H": 2}


def test_a_charge_is_parsed():
    assert Q.parse_formula("SO4^2-")["charge"] == -2


def test_an_unbalanced_charge_is_flagged():
    out = Q.chemistry_balance(["Na+"], ["Na"])
    assert out["ok"] is False and "الشحنة" in out["verdict"]


def test_a_short_sentence_is_not_enough_for_irab():
    assert Q.irab_context("جاء زيد", "زيد")["ok"] is False


def test_an_unmarked_target_is_refused():
    assert Q.irab_context("جاء زيد إلى المدرسة", "زيد", marked=False)["ok"] is False


def test_a_full_marked_sentence_passes():
    assert Q.irab_context("جاء زيد إلى المدرسة مبكرًا", "زيد")["ok"] is True


def test_a_witness_without_a_position_is_refused():
    out = Q.grammar_witness({"text": "وما نيل المطالب بالتمني", "source": "ديوان"})
    assert out["ok"] is False and "evidence_position" in out["missing"]


def test_a_complete_witness_passes():
    out = Q.grammar_witness({"text": "بيت", "source": "ديوان", "evidence_position": "ص ١٢"})
    assert out["ok"] is True


def test_an_undiacritized_verse_is_refused():
    assert Q.prosody_check("قفا نبك", "", "مفاعيلن فعولن")["ok"] is False


def test_an_unknown_taqti_unit_is_refused():
    out = Q.prosody_check("قِفَا نَبْكِ مِنْ ذِكْرَى حَبِيبٍ وَمَنْزِلِ", "", "مفاعيلن غلط")
    assert out["ok"] is False


def test_a_well_formed_verse_passes():
    out = Q.prosody_check("قِفَا نَبْكِ مِنْ ذِكْرَى حَبِيبٍ وَمَنْزِلِ", "",
                          "مفاعيلن مفاعيلن فعولن")
    assert out["ok"] is True


def test_a_verse_that_differs_from_the_approved_variant_is_refused():
    out = Q.prosody_check("قِفَا نَبْكِ مِنْ ذِكْرَى حَبِيبٍ وَمَنْزِلِ", "قِفَا نَبْكِ مِنْ ذِكْرَى",
                          "مفاعيلن")
    assert out["ok"] is False
