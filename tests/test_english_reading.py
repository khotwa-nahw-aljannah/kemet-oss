from kemet_ext import english_reading as R


def test_a_question_is_classified_and_explained_before_answering():
    out = R.question_kind("Why did the writer leave?", "سبب")
    assert out["explain_before_answer"] is True and out["kind"] == "سبب"


def test_an_unknown_question_kind_is_refused():
    assert R.question_kind("Why?", "مقارنة")["ok"] is False


def test_classifying_needs_a_question():
    assert R.question_kind("")["ok"] is False


def test_an_answer_needs_its_supporting_sentence():
    out = R.evidence_place("لأنه كان مريضًا")
    assert out["evidence_required"] is True and out["has_evidence"] is False


def test_a_supporting_sentence_satisfies_the_evidence_requirement():
    out = R.evidence_place("لأنه كان مريضًا", "He was ill that day.")
    assert out["has_evidence"] is True


def test_evidence_check_needs_an_answer():
    assert R.evidence_place("")["ok"] is False


def test_an_inference_is_labelled_and_asks_for_evidence():
    out = R.inference_check("الكاتب قلق", "مستنتجة")
    assert out["needs_evidence"] is True and out["kind"] == "مستنتجة"


def test_an_unlabelled_statement_is_refused():
    assert R.inference_check("عبارة", "ربما")["ok"] is False


def test_a_pronoun_reference_asks_for_the_sentence():
    out = R.pronoun_reference("it")
    assert out["cite_sentence"] is True and out["reference"] is None


def test_a_pronoun_reference_records_the_answer():
    out = R.pronoun_reference("it", "the storm", "It destroyed the village.")
    assert out["reference"] == "the storm" and out["sentence"]


def test_a_pronoun_is_required():
    assert R.pronoun_reference("")["ok"] is False


def test_a_cause_effect_relation_cites_the_signal():
    out = R.cause_effect("مطر غزير", "إلغاء الرحلة", "سبب", "therefore")
    assert out["cite_signal"] is True and out["signal"] == "therefore"


def test_an_unknown_cause_relation_is_refused():
    assert R.cause_effect("أ", "ب", "تسلسل")["ok"] is False


def test_a_cause_effect_needs_two_statements():
    assert R.cause_effect("أ", "")["ok"] is False


def test_guessing_a_word_asks_for_a_guess_before_the_reveal():
    out = R.guess_from_context("reluctant", ["He was reluctant to go.", "She refused."])
    assert out["guess_before_reveal"] is True and len(out["context"]) == 2


def test_guessing_needs_surrounding_sentences():
    assert R.guess_from_context("word", [])["ok"] is False


def test_a_fully_supported_answer_is_marked_supported():
    out = R.unsupported_answer("The storm destroyed the village.", ["storm", "village"])
    assert out["verdict"] == "مدعومة"


def test_a_partly_supported_answer_is_marked_partial():
    out = R.unsupported_answer("The storm was strong.", ["storm", "village"])
    assert out["verdict"] == "جزئية"


def test_an_unsupported_answer_gives_the_reason():
    out = R.unsupported_answer("The writer moved abroad.", ["storm"])
    assert out["verdict"] == "غير مدعومة" and out["give_reason"] is True


def test_support_checking_needs_passage_facts():
    assert R.unsupported_answer("إجابة", [])["ok"] is False


def test_an_answer_outside_the_scope_names_what_is_missing():
    out = R.answer_scope("اذكر سببين", "السبب الأول فقط", ["السبب الأول", "السبب الثاني"])
    assert out["missing"] == ["السبب الثاني"] and out["within_scope"] is False


def test_an_answer_inside_the_scope_passes():
    out = R.answer_scope("اذكر السبب", "لأن المطر غزير", ["لأن المطر غزير"])
    assert out["within_scope"] is True


def test_scope_review_needs_scope_terms():
    assert R.answer_scope("س", "ج", [])["ok"] is False


def test_paraphrase_choice_keeps_the_meaning_without_addition():
    out = R.paraphrase_choice("The road was blocked.", ["The way was blocked.", "The road was long."], 0)
    assert out["no_addition"] is True and out["answer_index"] == 0


def test_a_paraphrase_index_outside_the_options_is_refused():
    assert R.paraphrase_choice("x y", ["a", "b"], 5)["ok"] is False


def test_paraphrasing_needs_two_options():
    assert R.paraphrase_choice("x y", ["a"], 0)["ok"] is False


def test_the_mcq_review_explains_the_closest_distractor():
    out = R.mcq_review("What happened?", ["A", "B", "C"], 1, 2)
    assert out["correct"] == "B" and out["closest_distractor"] == "C"
    assert out["explain_exclusion"] is True


def test_an_mcq_index_outside_the_choices_is_refused():
    assert R.mcq_review("Q?", ["A", "B"], 7)["ok"] is False


def test_the_mcq_review_needs_two_choices():
    assert R.mcq_review("Q?", ["A"])["ok"] is False
