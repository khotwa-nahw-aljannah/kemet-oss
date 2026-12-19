from kemet_ext import learning_quality as L


def test_a_gap_between_ruling_and_evidence_is_detected():
    out = L.evidence_gap(85, 55)
    assert out["gap"] == 30 and out["gap_found"] is True and out["practice_questions"] == 2


def test_no_gap_when_both_are_close():
    assert L.evidence_gap(80, 75)["gap_found"] is False


def test_an_out_of_range_accuracy_is_refused():
    assert L.evidence_gap(120, 60)["ok"] is False


def test_the_same_rule_failing_twice_is_repeated_neglect():
    out = L.repeated_neglect("الشرط لا يسقط بالنسيان", 2, 3)
    assert out["repeated"] is True and out["quick_check_question"] == 1


def test_haste_is_distinguished_from_misunderstanding():
    assert L.repeated_neglect("قاعدة", 1, 1, hasty=True)["cause"] == "تسرع"


def test_a_rule_name_is_required():
    assert L.repeated_neglect("", 1, 1)["ok"] is False


def test_the_weakest_part_of_a_compound_question_is_found():
    out = L.compound_distraction([{"part": "الحكم", "lost": 1}, {"part": "الدليل", "lost": 4}])
    assert out["weakest_part"] == "الدليل" and out["decompose_before_answering"] is True


def test_a_compound_question_needs_two_parts():
    assert L.compound_distraction([{"part": "الحكم", "lost": 1}])["ok"] is False


def test_a_drop_under_rephrasing_means_rote_memorisation():
    out = L.rote_memorisation(90, 50)
    assert out["rote"] is True and out["test_one_question"] is True


def test_stable_accuracy_under_rephrasing_is_not_rote():
    assert L.rote_memorisation(80, 75)["rote"] is False


def test_improvement_on_a_specific_error_is_measured():
    out = L.error_improvement([40, 55, 80])
    assert out["change"] == 40 and out["improved"] is True


def test_a_persisting_error_is_flagged():
    assert L.error_improvement([60, 50])["still_stuck"] is True


def test_improvement_needs_two_attempts():
    assert L.error_improvement([60])["ok"] is False


def test_one_topic_gives_a_provisional_judgement():
    out = L.narrow_judgement(["شروط الوضوء"])
    assert out["provisional"] is True and out["suggest_other_angle"] is True


def test_three_topics_are_enough_for_a_firmer_judgement():
    assert L.narrow_judgement(["أ", "ب", "ج"])["provisional"] is False


def test_starting_with_a_solved_question_is_allowed():
    out = L.start_with_solved("مسألة محلولة في المواريث")
    assert out["read_steps_first"] is True and out["then_simple_practice"] is True


def test_a_solved_question_is_required():
    assert L.start_with_solved("")["ok"] is False


def test_a_short_session_is_fixed_and_not_forced_longer():
    out = L.fixed_short_session(10)
    assert out["forced_extension"] is False and out["minutes"] == 10


def test_a_short_session_needs_a_valid_length():
    assert L.fixed_short_session(0)["ok"] is False


def test_desire_is_not_required_to_start():
    out = L.desire_vs_execution("افتح الدرس")
    assert out["desire_required"] is False and out["review_after_minutes"] == 5


def test_a_start_needs_a_step():
    assert L.desire_vs_execution("")["ok"] is False


def test_an_imperfect_start_is_accepted():
    out = L.incomplete_start("اقرأ فقرة", "محدود")
    assert out["requires_perfect_state"] is False and out["focus"] == "محدود"


def test_an_unknown_focus_level_is_refused():
    assert L.incomplete_start("خطوة", "عالي جدًا")["ok"] is False


def test_hours_are_compared_with_completed_lessons():
    out = L.hours_vs_lessons(4, 2, "تشتت")
    assert out["per_hour"] == 0.5 and out["lost_cause"] == "تشتت"
    assert out["next_measure"] == "النتيجة لا الوقت"


def test_an_unknown_lost_cause_is_refused():
    assert L.hours_vs_lessons(4, 2, "نوم")["ok"] is False


def test_completion_needs_understanding_recall_and_practice():
    out = L.true_completion(["فهم الفكرة"])
    assert out["complete"] is False and "استرجاعها" in out["missing"]


def test_full_criteria_mean_true_completion():
    out = L.true_completion(list(L.COMPLETION_CRITERIA))
    assert out["complete"] is True and out["reading_alone_is_not_completion"] is True


def test_sessions_without_output_are_counted():
    out = L.hours_without_output([{"output": "حل ٣ مسائل"}, {}])
    assert out["without_output"] == 1 and out["needs_goal_per_session"] is True


def test_a_session_log_is_required():
    assert L.hours_without_output([])["ok"] is False


def test_net_focus_time_excludes_drift():
    out = L.sitting_vs_focus(60, 20)
    assert out["net"] == 40 and out["focus_ratio"] == 0.67


def test_more_distraction_than_total_is_refused():
    assert L.sitting_vs_focus(30, 40)["ok"] is False


def test_rereading_without_application_is_an_illusion():
    out = L.rereading_illusion(4, 0)
    assert out["illusion"] is True and out["replace_with_recall"] is True


def test_reading_with_application_is_not_an_illusion():
    out = L.rereading_illusion(2, 2)
    assert out["illusion"] is False and out["ratio"] == 1.0


def test_gaps_inside_a_completed_chapter_are_found():
    out = L.gaps_in_completed_chapter("الطهارة", ["الوضوء", "الغسل"], ["الوضوء"])
    assert out["gaps"] == ["الغسل"] and out["close_only_after_fill"] is True


def test_a_chapter_check_needs_headings():
    assert L.gaps_in_completed_chapter("الطهارة", [], [])["ok"] is False


def test_application_pending_after_explanation_is_flagged():
    out = L.application_after_explanation(["الوضوء", "الغسل"], ["الوضوء"])
    assert out["pending_application"] == ["الغسل"] and out["immediate_practice"] is True


def test_application_check_needs_explained_parts():
    assert L.application_after_explanation([], [])["ok"] is False
