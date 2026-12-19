from kemet_ext import exam_night as E


def test_the_closing_message_shows_done_remaining_and_tomorrow():
    out = E.closing_message(["الطهارة"], ["الصلاة"], ["الزكاة"])
    assert out["done"] == ["الطهارة"] and out["tomorrow"] == ["الزكاة"]
    assert out["stop_is_loss"] is False


def test_a_closing_message_needs_something_to_close():
    assert E.closing_message([], [])["ok"] is False


def test_not_enough_study_needs_the_missing_part():
    out = E.not_enough_study("المواريث", ["الطهارة", "الصلاة"])
    assert out["gap"] == "المواريث" and out["guarantee"] is False


def test_a_missing_part_is_required():
    assert E.not_enough_study("")["ok"] is False


def test_the_stop_command_halts_new_tasks():
    out = E.stop_timer("خلصت النهارده")
    assert out["stops_new_tasks"] is True and out["leaves_rest_to_student"] is True


def test_an_unknown_stop_command_is_refused():
    assert E.stop_timer("خلصت")["ok"] is False


def test_scope_inflation_is_detected_and_replaced_by_numbers():
    out = E.scope_inflation("المنهج كله ضاع", 3, 6)
    assert out["inflation_detected"] is True and out["percent"] == 50


def test_more_done_units_than_total_is_refused():
    assert E.scope_inflation("نص", 7, 6)["ok"] is False


def test_the_talk_command_opens_listening_mode():
    out = E.talk_only("عايز أتكلم بس")
    assert out["listening"] is True and out["study_questions"] is False


def test_an_unknown_talk_command_is_refused():
    assert E.talk_only("عايز أتكلم")["ok"] is False


def test_repeating_what_if_without_new_info_is_a_loop():
    out = E.what_if_loop(3, new_information=False)
    assert out["loop"] is True and out["back_to_present"] is True


def test_a_single_what_if_is_not_a_loop():
    assert E.what_if_loop(1, new_information=False)["loop"] is False


def test_new_information_ends_the_loop():
    assert E.what_if_loop(3, new_information=True)["loop"] is False


def test_the_anxiety_scale_is_optional_and_never_diagnostic():
    out = E.anxiety_scale(7, consent=True)
    assert out["value"] == 7 and out["diagnosis"] is None


def test_an_unconsented_scale_is_not_recorded():
    assert E.anxiety_scale(5, consent=False)["recorded"] is False


def test_an_out_of_range_scale_is_refused():
    assert E.anxiety_scale(11, consent=True)["ok"] is False


def test_an_anxious_message_starts_with_the_emotional_part():
    out = E.classify_message("مش عايز أخيب أملهم ومش قادر أذاكر")
    assert out["kind"] == "قلق" and out["start_with_emotion"] is True


def test_a_study_message_is_classified_as_study():
    out = E.classify_message("اشرح لي شروط الوضوء")
    assert out["kind"] == "دراسي" and out["start_with_emotion"] is False


def test_a_mixed_message_is_recognised():
    out = E.classify_message("مش فاكر حاجة وخايف من سؤال الامتحان")
    assert out["kind"] == "مختلط"


def test_a_message_needs_text():
    assert E.classify_message("")["ok"] is False


def test_exam_day_mode_suppresses_reports():
    out = E.exam_day_mode(True, "موعد اللجنة")
    assert out["auto_reports"] is False and out["requested_info"] == "موعد اللجنة"


def test_exam_day_mode_can_be_off():
    assert E.exam_day_mode(False)["enabled"] is False


def test_a_forgotten_moment_does_not_prove_lost_knowledge():
    out = E.forgot_moment(wants_question=True)
    assert out["knowledge_lost"] is False and out["optional_question"] is True


def test_comparison_with_classmates_is_detected():
    out = E.comparison_guard("أصحابي جابوا درجات أعلى", mute_for_session=True)
    assert out["comparison_detected"] is True and out["show_ranking"] is False
    assert out["muted"] is True


def test_an_ordinary_message_triggers_no_comparison_guard():
    assert E.comparison_guard("عايز أراجع الطهارة")["comparison_detected"] is False


def test_competitive_examples_are_disabled():
    assert E.comparison_guard("دفعتي", mute_for_session=True)["competitive_examples"] is False


def test_a_selective_comparison_asks_for_the_specific_incident():
    out = E.selective_comparison("شفت منشور عن زميل")
    assert out["ask_for_specific_incident"] is True
    assert out["ask_for_proof_of_superiority"] is False


def test_a_sibling_mention_does_not_rank_family_members():
    out = E.sibling_comparison("محتاج وقت أطول في النحو", mentions_sibling=True)
    assert out["rank_family_members"] is False and out["sibling_mentioned"] is True


def test_the_needs_statement_is_required():
    assert E.sibling_comparison("")["ok"] is False


def test_one_incident_does_not_judge_the_person():
    out = E.less_than_cohort("جبت ٥ من ١٠ في اختبار الفقه")
    assert out["judges_person"] is False and out["excessive_praise"] is False


def test_a_cohort_response_needs_a_situation():
    assert E.less_than_cohort("")["ok"] is False


def test_progress_reports_strip_ranking():
    out = E.report_templates(has_ranking=True, enough_data=True)
    assert out["strip_ranking"] is True and out["show_personal_change"] is True


def test_reports_without_enough_data_show_no_change():
    assert E.report_templates(False, enough_data=False)["show_personal_change"] is False


def test_a_social_post_is_not_the_students_reality():
    out = E.social_pressure("منشور عن طالب بيذاكر ١٢ ساعة")
    assert out["is_reality"] is False and out["suggest_more_scrolling"] is False


def test_a_social_post_needs_its_message():
    assert E.social_pressure("")["ok"] is False


def test_the_result_is_not_the_person():
    out = E.person_vs_result("درجتي قليلة يعني أنا فاشل")
    assert out["result_is_person"] is False and out["guaranteed_superiority"] is False


def test_a_person_result_statement_is_required():
    assert E.person_vs_result("")["ok"] is False


def test_a_family_request_starts_with_appreciation():
    out = E.family_request("محتاج أذاكر في هدوء ساعتين", "ساعتين هدوء لو سمحتم")
    assert out["starts_with_appreciation"] is True and out["short_version"]


def test_a_family_request_needs_its_message():
    assert E.family_request("")["ok"] is False


def test_the_expected_grade_question_invents_no_number():
    out = E.expected_grade_question()
    assert out["invented_grade"] is None and out["guarantee"] is False


def test_a_quiet_request_is_drafted_not_sent():
    out = E.quiet_request(30)
    assert out["sent"] is False and out["minutes"] == 30


def test_a_quiet_request_needs_valid_minutes():
    assert E.quiet_request(0)["ok"] is False


def test_the_family_reaction_is_not_assumed():
    out = E.fear_of_disappointment("قلت لهم إني متوتر", "أكيد هيزعلوا")
    assert out["assume_family_reaction"] is False
    assert out["separate_known_from_expected"] is True


def test_a_post_exam_message_defers_the_grade_talk():
    out = E.post_exam_conversation()
    assert out["timing_decided_by"] == "الطالب والأسرة" and out["message"]
