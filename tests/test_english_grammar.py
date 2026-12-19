from kemet_ext import english_grammar as G


def test_a_tense_transform_checks_every_change():
    out = G.tense_transform("He writes.", "ماضٍ بسيط", 2)
    assert out["check_all_changes"] is True and out["expected_changes"] == 2


def test_an_unsupported_tense_is_refused():
    assert G.tense_transform("He writes.", "أمر")["ok"] is False


def test_a_transform_needs_at_least_one_change():
    assert G.tense_transform("He writes.", "ماضٍ بسيط", 0)["ok"] is False


def test_a_tense_transform_needs_a_sentence():
    assert G.tense_transform("", "ماضٍ بسيط", 1)["ok"] is False


def test_the_passive_drill_reviews_three_things():
    out = G.passive_transform("They built the house.")
    assert out["check"] == ["الزمن", "الفاعل المساعد", "التوافق"]


def test_the_passive_drill_needs_a_sentence():
    assert G.passive_transform("")["ok"] is False


def test_reported_speech_lists_the_changes_it_explains():
    out = G.reported_speech("I will come tomorrow.", "Ahmed")
    assert out["speaker"] == "Ahmed" and "الضمائر" in out["explain_changes"]


def test_reported_speech_needs_a_direct_quote():
    assert G.reported_speech("")["ok"] is False


def test_a_conditional_keeps_its_type():
    out = G.conditional("لو درست لنجحت", "مخالف للماضي")
    assert out["explain_relation"] is True and out["kind"] == "مخالف للماضي"


def test_an_unknown_conditional_type_is_refused():
    assert G.conditional("موقف", "نوع رابع")["ok"] is False


def test_a_conditional_needs_a_situation():
    assert G.conditional("")["ok"] is False


def test_subject_verb_agreement_records_plurality():
    out = G.subject_verb_agreement("The students", "are", True)
    assert out["plural"] is True and out["explain_relation"] is True


def test_agreement_needs_both_parts():
    assert G.subject_verb_agreement("The student", "")["ok"] is False


def test_the_function_drill_requires_the_word_in_the_sentence():
    out = G.grammatical_function("He runs fast.", "fast", "ظرف")
    assert out["choose_form_after"] is True and out["function"] == "ظرف"


def test_a_word_outside_the_sentence_is_refused():
    assert G.grammatical_function("He runs fast.", "slowly")["ok"] is False


def test_a_quantifier_drill_marks_countability_and_asks_for_a_reason():
    out = G.quantifiers("water", False, "much")
    assert out["countable"] is False and out["give_reason"] is True


def test_a_quantifier_drill_needs_a_noun():
    assert G.quantifiers("")["ok"] is False


def test_a_modal_matches_its_degree_of_meaning():
    out = G.modal_by_meaning("إلزام", "must")
    assert out["explain_degree"] is True and out["options"] == ["must", "have to"]


def test_a_modal_that_does_not_match_the_meaning_is_refused():
    assert G.modal_by_meaning("نصيحة", "must")["ok"] is False


def test_an_unknown_modal_meaning_is_refused():
    assert G.modal_by_meaning("رغبة")["ok"] is False


def test_the_gerund_drill_accepts_both_forms():
    out = G.gerund_or_infinitive("enjoy", "enjoy doing", "مصدر بـ-ing")
    assert out["explain_choice"] is True


def test_an_unknown_form_is_refused():
    assert G.gerund_or_infinitive("enjoy", "", "مصدر مجرد")["ok"] is False


def test_conditional_tense_agreement_needs_both_clauses():
    assert G.conditional_tense_check("If he comes", "")["ok"] is False


def test_conditional_tense_check_explains_agreement():
    out = G.conditional_tense_check("If he comes", "we will start")
    assert out["explain_agreement"] is True


def test_a_question_is_built_from_a_short_answer():
    out = G.question_from_answer("In Cairo.", "Where")
    assert out["check"] == ["أداة الاستفهام", "ترتيب بقية الجملة"]


def test_building_a_question_needs_an_answer():
    assert G.question_from_answer("")["ok"] is False


def test_two_contrasting_sentences_are_joined_three_ways():
    out = G.contrast_join("He is rich.", "He is unhappy.")
    assert out["ways"] == 3 and out["explain_structure"] is True


def test_contrast_joining_needs_two_sentences():
    assert G.contrast_join("He is rich.", "")["ok"] is False


def test_grammar_questions_come_from_structures_inside_the_text():
    out = G.grammar_questions_from_text("He has been working here since 2020.", ["has been working"])
    assert out["questions"] == 1 and out["keep_level"] is True


def test_a_structure_missing_from_the_text_is_refused():
    assert G.grammar_questions_from_text("نص", ["was going"])["ok"] is False


def test_generating_questions_needs_structures():
    assert G.grammar_questions_from_text("نص", [])["ok"] is False


def test_explaining_a_choice_needs_the_rule_first():
    out = G.explain_choice("He ___ to school yesterday.", "زمن ماضٍ")
    assert out["rule_required_first"] is True and out["rule"] == "زمن ماضٍ"


def test_explaining_a_choice_needs_a_question():
    assert G.explain_choice("")["ok"] is False
