from kemet_ext import english_writing as W


def test_a_correction_names_the_problem_and_adds_an_example():
    out = W.correct_sentence("He go to school.", "He goes to school.", "زمن الفعل", "فاعل مفرد")
    assert out["another_example"] is True and out["kind"] == "زمن الفعل"


def test_a_correction_without_a_change_is_refused():
    assert W.correct_sentence("He goes.", "He goes.")["ok"] is False


def test_an_unknown_error_kind_is_refused():
    assert W.correct_sentence("x y", "y x", "نبرة")["ok"] is False


def test_a_correction_needs_the_student_sentence():
    assert W.correct_sentence("")["ok"] is False


def test_the_reader_view_counts_confusing_spots_and_explains_cohesion():
    out = W.paragraph_as_reader("فقرة قصيرة", 2)
    assert out["spots"] == 2 and out["explain_cohesion"] is True


def test_a_reader_review_needs_a_paragraph():
    assert W.paragraph_as_reader("")["ok"] is False


def test_a_linker_needs_a_known_relation():
    out = W.connectors("سبب", "It rained.", "The match stopped.", "because")
    assert out["relation"] == "سبب" and out["explain_alternatives"] is True


def test_an_unknown_relation_is_refused():
    assert W.connectors("مقارنة", "a", "b")["ok"] is False


def test_linkers_need_two_sentences():
    assert W.connectors("سبب", "a", "")["ok"] is False


def test_an_ambiguous_pronoun_asks_for_rephrasing():
    out = W.pronoun_check(["Ahmed met Ali and he was tired."])
    assert out["ambiguous"] is True and out["ask_rephrase"] is True


def test_a_stated_reference_removes_the_ambiguity():
    out = W.pronoun_check(["Ahmed met Ali and he was tired."], "Ahmed")
    assert out["ambiguous"] is False and out["ask_rephrase"] is False


def test_a_pronoun_check_needs_text():
    assert W.pronoun_check([])["ok"] is False


def test_tense_shifts_are_counted_and_the_legitimate_case_explained():
    out = W.tense_consistency(["He walked.", "Then he stops."], 1)
    assert out["unjustified"] == 1 and out["explain_legitimate_shift"] is True


def test_a_tense_review_needs_a_paragraph():
    assert W.tense_consistency([])["ok"] is False


def test_word_order_finds_the_first_difference():
    out = W.word_order("He always is late.", "He is always late.")
    assert out["difference_at"] == 1 and out["same_order"] is False


def test_identical_order_is_reported_as_same():
    out = W.word_order("He is late.", "He is late.")
    assert out["same_order"] is True and out["difference_at"] is None


def test_word_order_needs_a_sentence():
    assert W.word_order("")["ok"] is False


def test_an_adjective_role_is_accepted():
    out = W.adjective_or_adverb(["quick"], "صفة")
    assert out["explain_choice"] is True


def test_an_unknown_role_is_refused():
    assert W.adjective_or_adverb(["quick"], "اسم")["ok"] is False


def test_the_article_check_accepts_a_zero_article():
    out = W.article_check(["water"], "∅")
    assert out["reason_each_place"] is True and out["tool"] == "∅"


def test_an_unknown_article_is_refused():
    assert W.article_check(["book"], "some")["ok"] is False


def test_a_question_must_end_with_a_question_mark():
    assert W.question_build("Where you are going")["ok"] is False


def test_a_question_records_its_auxiliary():
    out = W.question_build("Where are you going?")
    assert out["auxiliary_first"] == "Where" and out["check_subject_order"] is True


def test_an_off_topic_sentence_is_pulled_out_with_a_better_place():
    out = W.single_idea_paragraph("الفكرة: الصبر", ["جملة داعمة", "جملة خارجة"], "جملة خارجة")
    assert out["off_topic"] == "جملة خارجة" and out["suggest_better_place"] is True
    assert out["supporting"] == ["جملة داعمة"]


def test_the_editor_needs_a_topic_and_support():
    assert W.single_idea_paragraph("فكرة", [])["ok"] is False


def test_the_essay_simulator_needs_a_title_and_structure():
    out = W.essay_simulator("My School", 2, 3, True)
    assert out["correct_draft"] is True and out["conclusion"] is True


def test_an_essay_without_supporting_sentences_is_refused():
    assert W.essay_simulator("My School", 2, 0)["ok"] is False
