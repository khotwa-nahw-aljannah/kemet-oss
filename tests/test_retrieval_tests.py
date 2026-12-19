from kemet_ext import retrieval_tests as T


def test_the_first_retrieval_follows_the_lesson():
    out = T.after_lesson("18:00")
    assert out["first_retrieval"] == "18:00" and out["editable"] is True


def test_the_first_retrieval_can_follow_the_leaving_time():
    assert T.after_lesson("18:00", "18:30")["first_retrieval"] == "18:30"


def test_a_retrieval_after_a_lesson_needs_the_end_time():
    assert T.after_lesson("")["ok"] is False


def test_the_morning_question_comes_before_any_text():
    out = T.morning_question("اذكر شروط الوضوء")
    assert out["text_shown_first"] is False and out["record_result"] is True


def test_a_morning_question_needs_text():
    assert T.morning_question("")["ok"] is False


def test_a_blank_page_test_hides_the_text_and_scores():
    out = T.blank_page("الطهارة", "الوضوء والغسل والتيمم", ["الوضوء", "الغسل", "التيمم"])
    assert out["hidden_text"] is True and out["score"] == 100


def test_a_blank_page_test_shows_missing_points():
    out = T.blank_page("الطهارة", "الوضوء", ["الوضوء", "التيمم"])
    assert out["missing"] == ["التيمم"]


def test_a_blank_page_test_needs_a_recall_attempt():
    assert T.blank_page("الطهارة", "", ["الوضوء"])["ok"] is False


def test_subheading_recall_shows_what_was_missed():
    out = T.from_subheading("شروط الوضوء", ["النية"], ["النية", "الترتيب"])
    assert out["missed"] == ["الترتيب"]


def test_subheading_recall_needs_expected_points():
    assert T.from_subheading("عنوان", ["أ"], [])["ok"] is False


def test_a_hint_before_an_attempt_is_refused():
    out = T.hint_after_attempt(hint_used=True, attempt_sent=False)
    assert out["ok"] is False and out["hint_allowed"] is False


def test_a_hint_after_an_attempt_is_recorded():
    out = T.hint_after_attempt(hint_used=True, attempt_sent=True)
    assert out["record_need"] is True


def test_a_new_example_must_stay_in_scope():
    assert T.new_example_test("مثال جديد", in_scope=False)["ok"] is False


def test_a_new_example_with_its_rule_recall_passes():
    out = T.new_example_test("مثال جديد", in_scope=True, recalled_rule="القاعدة")
    assert out["separate_result"] is True and out["rule_recalled"] == "القاعدة"


def test_a_relation_test_flags_a_missing_relation():
    out = T.relation_test("الطهارة", "الصلاة")
    assert out["weak_link"] is True


def test_a_stated_relation_is_recorded():
    assert T.relation_test("الطهارة", "الصلاة", "شرط")["weak_link"] is False


def test_explaining_from_memory_does_not_require_exact_wording():
    out = T.explain_from_memory("الشرط", "حاجة لازم تتوفر الأول", ["لازم تتوفر"])
    assert out["requires_exact_wording"] is False and out["missing_meanings"] == []


def test_explaining_from_memory_flags_missing_meanings():
    out = T.explain_from_memory("الشرط", "كلام", ["لازم تتوفر"])
    assert out["missing_meanings"] == ["لازم تتوفر"]


def test_a_term_test_shows_no_options_by_default():
    out = T.term_from_name("الاستصحاب")
    assert out["options_shown"] is False


def test_a_term_test_needs_the_term():
    assert T.term_from_name("")["ok"] is False


def test_a_failed_transition_gets_rescheduled():
    out = T.segment_transition("نهاية المقطع", "بداية التالي", correct=False)
    assert out["schedule_if_failed"] is True


def test_a_correct_transition_passes():
    assert T.segment_transition("أ", "ب", correct=True)["schedule_if_failed"] is False


def test_free_order_test_has_no_ready_options():
    out = T.free_order_test(["أ", "ب", "ج"], ["أ", "ب", "ج"])
    assert out["correct"] is True and out["given_options"] is False


def test_a_wrong_free_order_is_detected():
    assert T.free_order_test(["أ", "ب"], ["ب", "أ"])["correct"] is False


def test_free_order_needs_at_least_two_items():
    assert T.free_order_test(["أ"], ["أ"])["ok"] is False


def test_limit_words_are_extracted():
    out = T.limit_words("الوضوء شرط فقط عند القدرة")
    assert "فقط" in out["limit_words"] and out["test_positions"] is True


def test_a_text_without_limit_words_passes_cleanly():
    assert T.limit_words("الوضوء شرط")["test_positions"] is False


def test_negation_is_detected_in_the_original():
    out = T.negation_check("لا تصح الصلاة بلا طهارة", "لا تصح الصلاة بدون طهارة")
    assert out["has_negation"] is True and out["negation_kept"] is True


def test_a_rewrite_that_drops_the_negation_is_unsafe():
    out = T.negation_check("لا تصح الصلاة بلا طهارة", "تصح الصلاة بطهارة")
    assert out["safe"] is False


def test_reading_is_not_counted_in_mastery():
    out = T.reading_vs_recall(5, 2)
    assert out["reading_counted"] is False and "الاسترجاع" in out["mastery_uses"]


def test_an_invalid_count_is_refused():
    assert T.reading_vs_recall(-1, 2)["ok"] is False


def test_a_big_gap_between_recognition_and_recall_is_an_illusion():
    out = T.recognition_illusion(40, 90)
    assert out["illusion"] is True and out["gap"] == 50


def test_similar_recall_and_recognition_show_no_illusion():
    assert T.recognition_illusion(80, 85)["illusion"] is False


def test_an_out_of_range_score_is_refused():
    assert T.recognition_illusion(40, 120)["ok"] is False


def test_a_supported_answer_is_not_counted_as_independent():
    out = T.independent_attempt(used_hint=True)
    assert out["independent"] is False and out["counts_in_independent_rate"] is False


def test_a_self_written_answer_counts_as_independent():
    out = T.independent_attempt(used_hint=False)
    assert out["independent"] is True
