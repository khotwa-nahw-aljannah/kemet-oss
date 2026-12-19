from kemet_ext import english_lexicon as E


def test_a_root_family_lists_derivatives_and_asks_for_function_and_example():
    out = E.root_family("act", ["action", "active", "actor"])
    assert out["root"] == "act" and len(out["family"]) == 3
    assert out["needs_function_and_example"] is True


def test_a_root_family_needs_a_root():
    assert E.root_family("", ["action"])["ok"] is False


def test_a_root_without_derivatives_is_refused():
    assert E.root_family("act", [])["ok"] is False


def test_two_similar_sentences_ask_for_a_choice_first():
    out = E.choose_between("He said a few words.", "He said few words.", ["a few", "few"])
    assert out["ask_choice_first"] is True and out["explain_context_effect"] is True


def test_choosing_needs_two_options():
    assert E.choose_between("a", "b", ["few"])["ok"] is False


def test_choosing_needs_both_sentences():
    assert E.choose_between("", "b", ["a", "b"])["ok"] is False


def test_a_word_is_tested_in_a_new_context_then_compared():
    out = E.word_in_new_context("bank", "The river bank was muddy.")
    assert out["compare_meanings"] is True and out["context"]


def test_a_new_context_needs_a_word():
    assert E.word_in_new_context("", "x")["ok"] is False


def test_polysemy_lists_each_sense_with_its_own_sentence_slot():
    out = E.polysemy("light", ["خفيف", "ضوء"])
    assert len(out["senses"]) == 2 and out["ask_intended_sense"] is True


def test_a_single_sense_is_not_polysemy():
    assert E.polysemy("light", ["ضوء"])["ok"] is False


def test_compound_expressions_show_natural_meaning_and_a_situation():
    out = E.compound_expressions(["give up", "look after"])
    assert out["natural_meaning"] is True and out["usage_situation"] is True


def test_compound_expressions_need_input():
    assert E.compound_expressions([])["ok"] is False


def test_the_preposition_drill_always_offers_the_correct_preposition():
    out = E.preposition_drill("depend", "on", ["in", "at"])
    assert "on" in out["options"] and out["missing"] == "حرف الجر"


def test_a_preposition_drill_needs_both_parts():
    assert E.preposition_drill("depend", "", ["on"])["ok"] is False


def test_similar_spelling_pairs_need_a_clear_context_sentence():
    out = E.similar_spelling([["affect", "effect"]], "The ___ was huge.", "effect")
    assert out["clear_context_required"] is True and out["answer"] == "effect"


def test_an_answer_outside_the_pairs_is_refused():
    assert E.similar_spelling([["affect", "effect"]], "x", "impact")["ok"] is False


def test_similar_spelling_needs_pairs():
    assert E.similar_spelling([], "x", "y")["ok"] is False


def test_the_odd_word_is_found_and_a_natural_alternative_given():
    out = E.odd_word_out("I purchased a bread.", "purchased", "bought", "أقل رسمية")
    assert out["alternative"] == "bought" and out["separate_meaning_from_register"] is True


def test_an_odd_word_not_in_the_sentence_is_refused():
    assert E.odd_word_out("I bought bread.", "purchased")["ok"] is False


def test_phrasal_verbs_build_a_meaning_example_question_row_each():
    out = E.phrasal_verbs(["give up", {"verb": "put off"}])
    assert len(out["items"]) == 2 and out["ask_test_question"] is True


def test_phrasal_verbs_need_input():
    assert E.phrasal_verbs([])["ok"] is False


def test_meaning_is_tested_without_translation():
    out = E.meaning_without_translation("a place where books are kept", "library")
    assert out["no_translation"] is True and out["accept_explanation"] is True


def test_a_definition_is_required():
    assert E.meaning_without_translation("")["ok"] is False


def test_three_roles_place_each_form_in_its_own_sentence():
    out = E.three_roles("create", "creation", "create", "creative")
    assert out["sentence_each"] is True and out["roles"]["noun"] == "creation"


def test_three_roles_need_at_least_one_form():
    assert E.three_roles("create")["ok"] is False


def test_recall_by_description_reveals_the_answer_afterwards():
    out = E.recall_by_description("مكان تحفظ فيه الكتب", "library")
    assert out["reveal_after_answer"] is True


def test_a_description_that_contains_the_answer_is_refused():
    assert E.recall_by_description("the library", "library")["ok"] is False


def test_an_unsupported_description_language_is_refused():
    assert E.recall_by_description("وصف", "x", "fr")["ok"] is False
