from kemet_ext import bank_quality as B


def test_gap_log_records_skipped_paragraph():
    out = B.gap_log(["ف١", "ف٢", "ف٣"], ["ف١", "ف٣"])
    assert out["pass"] is False and out["missing"] == ["ف٢"]
    assert B.gap_log(["ف١"], ["ف١"])["pass"] is True


def test_book_examples_and_margin_notes():
    assert B.book_examples_coverage(["أ", "ب"], ["أ"])["missing"] == ["ب"]
    assert B.margin_notes_used([], [])["pass"] is True
    assert B.margin_notes_used(["حاشية"], [])["unused"] == ["حاشية"]


def test_pronoun_reference_single_candidate():
    assert B.pronoun_reference("قال أحمد إنه ناجح", ["أحمد", "محمد"])["pass"] is True
    assert B.pronoun_reference("قال أحمد ومحمد إنه ناجح", ["أحمد", "محمد"])["pass"] is False


def test_answer_position_pattern():
    assert B.answer_position_pattern([0] * 7 + [1, 2, 3])["pass"] is False
    assert B.answer_position_pattern([0, 1, 2, 3, 0, 1, 2, 3, 0, 1])["pass"] is True
    assert B.answer_position_pattern([0, 1])["ok"] is False


def test_grammatical_leak_detects_gender_clue():
    assert B.grammatical_leak("الذي جاء؟", ["فاعل", "مفعولة"])["pass"] is False
    assert B.grammatical_leak("جاء الطالب", ["فاعل", "مفعول"])["pass"] is True


def test_ordered_answer_needs_explicit_order():
    assert B.ordered_answer_needs_order(["أ", "ب"], False)["pass"] is False
    assert B.ordered_answer_needs_order(["أ"], False)["pass"] is True


def test_chronology_close_or_disputed():
    assert B.chronology_question([622, 623])["pass"] is False
    assert B.chronology_question([610, 700])["pass"] is True
    assert B.chronology_question([610, 700], disputed=True)["pass"] is False


def test_self_revealing_question():
    assert B.self_revealing("ما عاصمة فرنسا؟", ["فرنسا"])["pass"] is False
    assert B.self_revealing("ما عاصمة فرنسا؟", ["باريس"])["pass"] is True


def test_balanced_comparison():
    assert B.balanced_comparison(["أ", "ب"], [])["pass"] is False
    assert B.balanced_comparison(["أ"], ["ب"])["pass"] is True


def test_disguised_easy():
    assert B.disguised_easy(500, 1)["pass"] is False
    assert B.disguised_easy(500, 3)["pass"] is True
    assert B.disguised_easy("كبير", 1)["ok"] is False


def test_time_fit_by_question_type():
    assert B.time_fit("اختيارات", 60)["pass"] is True
    assert B.time_fit("مقالي", 60)["pass"] is False
    assert B.time_fit("نوع غريب", 30)["ok"] is False


def test_guessing_rate():
    assert B.guessing_rate(4, 90, 100)["pass"] is False
    assert B.guessing_rate(4, 30, 100)["pass"] is True
    assert B.guessing_rate(4, 3, 5)["pass"] is None


def test_weak_distractor_needs_sample():
    assert B.weak_distractor("خيار", 0, 30)["pass"] is False
    assert B.weak_distractor("خيار", 0, 5)["pass"] is None


def test_difficulty_stability_and_time_conflict():
    assert B.difficulty_stability([0.5, 0.9])["pass"] is False
    assert B.difficulty_stability([0.6, 0.7])["pass"] is True
    assert B.difficulty_time_conflict("صعب", 30, 100)["pass"] is False
    assert B.difficulty_time_conflict("صعب", 100, 100)["pass"] is True


def test_step_variety_and_hint_resistance():
    assert B.step_variety([1, 1, 1])["pass"] is False
    assert B.step_variety([1, 2])["pass"] is True
    assert B.hint_resistance(0.3, 0.9)["pass"] is False
    assert B.hint_resistance(0.8, 0.85)["pass"] is True


def test_small_sample_and_grammatical_agent():
    assert B.discrimination_sample(10)["pass"] is False
    assert B.discrimination_sample(40)["pass"] is True
    assert B.grammatical_agent(False)["pass"] is False


def test_same_mark_different_place():
    rows = [{"mark": "الضمة", "place": "فاعل"}, {"mark": "الضمة", "place": "مفعول"}]
    assert B.same_mark_different_place(rows)["pass"] is True
    assert B.same_mark_different_place([])["ok"] is False


def test_isnad_and_riwayah():
    assert B.isnad_variation(False)["pass"] is False
    assert B.riwayah_vs_lafz("نص")["pass"] is False
    assert B.riwayah_vs_lafz("كلاهما")["pass"] is True
    assert B.riwayah_vs_lafz("غير معروف")["ok"] is False


def test_templates_for_givens_and_errors():
    assert B.missing_given_template(["أ", "ب"], ["أ", "ب", "ج"])["missing"] == ["ج"]
    assert B.find_error_template(["خطوة صح", "خطوة فيها خطأ"])["wrong"] == [2]
    assert B.find_error_template(["صح", "صح"])["pass"] is False
    assert B.proof_order(["١", "٢", "٣"])["pass"] is True
    assert B.draw_from_givens(["أ"])["pass"] is False
    assert B.boundary_case("قاعدة", False)["pass"] is False


def test_duplicates_and_essay_space():
    assert B.cross_bank_duplicate(["س١"], ["س١"])["pass"] is False
    assert B.example_duplicate(["مثال", "مثال"])["pass"] is False
    assert B.essay_space(30, 600, 100)["pass"] is True
    assert B.essay_space(10, 600, 100)["pass"] is False


def test_term_precision_and_classify():
    assert B.term_precision(["مصطلح", "مصطلحات"])["pass"] is True
    assert B.term_precision(["علم", "عالم"])["pass"] is False
    assert B.classify_statement("عبارة", ["نوع١", "نوع٢"])["pass"] is True


def test_split_paragraph_cause_effect_order_text_complete_odd():
    out = B.split_paragraph("نص", "نص وزيادة")
    assert out["changed"] is True and out["split"] is True
    assert B.cause_effect("لماذا يحدث كذا؟")["pass"] is True
    assert B.cause_effect("لماذا يحدث وما نتيجته؟")["pass"] is False
    assert B.order_text(["أ", "ب", "ج"])["pass"] is True
    assert B.complete_text("الفرض واجب", "الفرض")["pass"] is True
    assert B.odd_one_out(["فاعل", "فاعلية", "فاعلون", "حرف"])["pass"] is True
