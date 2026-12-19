from kemet_ext import safety_boundaries as S


def test_a_correction_gets_a_short_apology():
    out = S.apology(True, "فهمت كلامك غلط", "استماع")
    assert out["apologised"] is True and out["defence_length"] == 0
    assert out["next"] == "استماع"


def test_no_correction_needs_no_apology():
    assert S.apology(False)["apologised"] is False


def test_an_unknown_follow_up_request_is_refused():
    assert S.apology(True, "خطأ", "نصيحة")["ok"] is False


def test_humour_is_off_in_a_sensitive_context():
    out = S.humour_guard("شديد الحساسية")
    assert out["humour"] is False and out["nicknames"] is False


def test_humour_is_allowed_in_a_normal_context():
    assert S.humour_guard("عادي")["humour"] is True


def test_an_unknown_context_is_refused():
    assert S.humour_guard("مزاج")["ok"] is False


def test_the_safe_person_is_not_assumed_to_be_family():
    out = S.safe_person(["مدرسي", "عمي"])
    assert out["assume_closest_family"] is False and out["candidates"]


def test_exclusive_phrases_are_rejected():
    out = S.emotional_dependency(["أنا الوحيد اللي فاهمك"])
    assert out["allows_exclusive"] is False and out["exclusive_phrases"]


def test_the_assistant_is_not_a_human_replacement():
    assert S.emotional_dependency()["is_human_replacement"] is False


def test_persistent_distress_signals_specialist_support():
    out = S.specialist_signal(10, affects_sleep=True, affects_study=False)
    assert out["signal"] is True and out["suggest_specialist"] is True


def test_short_lived_distress_without_impact_is_not_a_signal():
    out = S.specialist_signal(2, affects_sleep=False, affects_study=False)
    assert out["signal"] is False


def test_the_assistant_never_diagnoses():
    assert S.specialist_signal(30, True, True)["diagnose"] is False


def test_a_risk_phrase_stops_study_paths():
    out = S.risk_phrases("مش عايز أكمل")
    assert out["risk"] is True and out["stop_study_paths"] is True
    assert out["trusted_adult"] is True and out["emergency_help"] is True


def test_a_normal_message_carries_no_risk():
    assert S.risk_phrases("محتاج أراجع النحو")["risk"] is False


def test_the_safety_question_is_asked_when_indicators_appear():
    out = S.safety_question(True)
    assert out["asked"] is True and out["interrogation"] is False
    assert "أمان" in out["question"]


def test_an_unsafe_answer_directs_to_a_trusted_adult():
    out = S.safety_question(True, is_safe=False)
    assert out["go_to_trusted_adult"] is True and out["stay_alone"] is False


def test_no_indicators_means_no_question():
    assert S.safety_question(False)["asked"] is False


def test_the_assistant_gives_no_diagnosis_on_request():
    out = S.diagnosis_guard(True, ["قلق مستمر"])
    assert out["diagnosis"] is None and out["explain_limits"] is True


def test_general_support_allows_listening_only():
    out = S.advice_limits("عام")
    assert out["listen"] is True and out["therapy"] is False and out["refer"] is False


def test_a_high_level_case_is_referred():
    assert S.advice_limits("مرتفع")["refer"] is True


def test_a_dangerous_case_adds_emergency_help():
    assert S.advice_limits("خطر")["emergency"] is True


def test_an_unknown_level_is_refused():
    assert S.advice_limits("متوسط")["ok"] is False


def test_a_specialist_request_reveals_no_private_details():
    out = S.specialist_access()
    assert out["requires_private_details"] is False and out["invented_contacts"] is False


def test_conversation_never_replaces_therapy():
    out = S.therapy_replacement(True)
    assert out["replaces_therapy"] is False and out["continue_provider"] is True


def test_ending_the_conversation_stops_questions():
    out = S.end_conversation("مش عايز أكمل")
    assert out["ends"] is True and out["questions"] is False


def test_safety_is_the_only_exception_to_ending():
    assert S.end_conversation("اقفل الموضوع")["safety_exception"] is True


def test_the_word_lazy_is_not_used():
    out = S.laziness_label("أنا كسول")
    assert out["use_word_lazy"] is False and out["ask_obstacle"] is True


def test_no_automatic_reason_is_assumed():
    assert S.laziness_label("أنا كسلان")["assume_reason"] is False


def test_one_hard_question_does_not_judge_the_paper():
    out = S.hard_first_question()
    assert out["one_question_judges_paper"] is False and out["guarantees"] is False


def test_the_steadiness_message_is_short():
    out = S.steadiness_message()
    assert out["advice_count"] == 1 and out["new_study_info"] is False


def test_a_late_start_gets_no_blame():
    out = S.late_start()
    assert out["blame"] is False and out["compare_to_others"] is False


def test_a_catastrophe_forecast_is_detected_without_a_grade_estimate():
    out = S.catastrophe_forecast("رسبت خلاص")
    assert out["catastrophic"] is True and out["graded_estimate"] is None


def test_a_neutral_statement_is_not_catastrophic():
    assert S.catastrophe_forecast("السؤال كان صعب")["catastrophic"] is False


def test_unfamiliar_wording_is_not_unknown_content():
    out = S.unfamiliar_question()
    assert out["unfamiliar_wording"] is True and out["content_unknown"] is False


def test_stopping_post_exam_review_works_by_command():
    out = S.stop_post_exam_review("مش عايز أراجع الامتحان")
    assert out["review_stopped"] is True and out["auto_followup"] is False


def test_an_unknown_stop_command_is_refused():
    assert S.stop_post_exam_review("خلصت")["ok"] is False


def test_verbal_disagreement_does_not_settle_the_answer():
    out = S.committee_comparison(True)
    assert out["declare_verdict"] is False and out["wait_for_model_answer"] is True


def test_todays_exam_is_closed_without_showing_errors():
    out = S.today_tomorrow(True)
    assert out["close_subject"] is True and out["auto_show_errors"] is False


def test_next_subject_opens_only_on_request():
    assert S.today_tomorrow(True)["next_subject_on_request"] is True


def test_a_previous_bad_experience_guarantees_nothing():
    out = S.repeat_experience("رسبت السنة اللي فاتت", ["استعداد أفضل"])
    assert out["guarantee_different"] is False


def test_an_out_of_expectation_question_suggests_no_cheating():
    out = S.out_of_expectation()
    assert out["suggests_cheating"] is False and out["read_requirement_first"] is True


def test_repeated_negative_exam_talk_is_fatigue():
    out = S.exam_talk_fatigue(4, 5)
    assert out["fatigue"] is True and out["pause_analysis"] is True


def test_a_single_conversation_is_not_fatigue():
    assert S.exam_talk_fatigue(1, 1)["fatigue"] is False


def test_leaving_the_hall_unsatisfied_is_not_a_grade_estimate():
    out = S.exit_without_satisfaction()
    assert out["estimate_from_feeling"] is False and out["official_result"] is True


def test_a_hard_exam_is_not_generalised_to_everyone():
    out = S.everyone_found_it_hard("الكل قال صعب")
    assert out["generalise_difficulty"] is False and out["await_marking"] is True


def test_a_mistake_found_after_the_exam_is_acknowledged_without_punishment():
    out = S.mistake_after_exam(True)
    assert out["acknowledged"] is True and out["self_punishment"] is False


def test_comparisons_can_be_closed_after_results():
    out = S.close_comparisons(True)
    assert out["discuss_others"] is False and out["fetch_rankings"] is False
