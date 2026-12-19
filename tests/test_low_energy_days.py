from kemet_ext import low_energy_days as L


def test_a_light_review_has_no_quiz_and_no_grades():
    out = L.light_review("النحو", "قراءة موجهة")
    assert out["no_quiz"] is True and out["no_grades"] is True


def test_an_unknown_light_review_mode_is_refused():
    assert L.light_review("النحو", "امتحان")["ok"] is False


def test_a_light_review_needs_a_topic():
    assert L.light_review("")["ok"] is False


def test_an_analogy_links_back_to_the_rule_with_one_point():
    out = L.everyday_analogy("الاستصحاب", "الأصل بقاء ما كان")
    assert out["link_back_to_rule"] is True and out["one_point_only"] is True


def test_an_analogy_needs_the_idea():
    assert L.everyday_analogy("")["ok"] is False


def test_a_quiet_reward_stops_after_the_step():
    out = L.quiet_reward("قرأت صفحتين")
    assert out["stop_after"] is True and out["no_extra_task"] is True


def test_the_mastered_list_boosts_confidence():
    out = L.mastered_list(["الطهارة", "الفاعل"])
    assert out["boost_confidence"] is True and out["then_light_review"] is True


def test_the_mastered_list_needs_items():
    assert L.mastered_list([])["ok"] is False


def test_short_retrieval_runs_five_minutes_with_one_line_answers():
    out = L.short_retrieval(["ما الفاعل؟"], 5)
    assert out["one_line_answers"] is True and out["stop_if_tired"] is True


def test_a_too_long_retrieval_session_is_refused():
    assert L.short_retrieval(["س"], 40)["ok"] is False


def test_term_simplification_defers_exact_wording():
    out = L.simplify_terms(["الاستحسان"])
    assert out["plain_language"] is True and out["defer_exact_wording"] is True


def test_term_simplification_needs_terms():
    assert L.simplify_terms([])["ok"] is False


def test_compound_questions_are_deferred():
    out = L.defer_compound(["سؤال قصير"])
    assert out["defer_compound"] is True and out["short_direct_only"] is True


def test_the_continuity_nudge_values_a_small_step():
    out = L.continuity_nudge()
    assert out["one_small_step"] is True and out["count_as_done"] is True


def test_a_light_session_counts_as_continuity():
    out = L.light_session_label()
    assert out["counts_as_continuity"] is True and out["no_heavy_expectation"] is True


def test_softening_a_question_answers_the_easy_part_first():
    out = L.soften_question("سؤال مركب", "الجزء الأول")
    assert out["answer_easy_first"] is True and out["small_win"] is True


def test_softening_needs_a_question():
    assert L.soften_question("")["ok"] is False


def test_a_device_failure_falls_back_to_paper_or_mental_review():
    out = L.device_fallback(True, ["سؤال ورقي"])
    assert out["paper_or_mental"] is True and out["no_device_needed"] is True


def test_a_working_device_continues_online():
    out = L.device_fallback(False)
    assert out["continue_online"] is True


def test_old_error_review_is_an_easy_win():
    out = L.old_error_review("الفاعل مرفوع")
    assert out["easy_win"] is True and out["no_new_hard_lesson"] is True


def test_old_error_review_needs_something_to_review():
    assert L.old_error_review()["ok"] is False


def test_non_urgent_tasks_are_deferred_quietly():
    out = L.defer_non_urgent([{"task": "تلخيص", "urgent": False},
                              {"task": "واجب الغد", "urgent": True}])
    assert out["deferred"] == ["تلخيص"] and out["keep"] == ["واجب الغد"]
    assert out["quiet_reschedule"] is True


def test_deferring_needs_tasks():
    assert L.defer_non_urgent([])["ok"] is False


def test_confidence_is_rebuilt_with_one_clear_question():
    out = L.rebuild_confidence("سؤال سهل", True)
    assert out["no_complexity"] is True and out["check_answer"] is True


def test_rebuilding_confidence_needs_a_question():
    assert L.rebuild_confidence("")["ok"] is False


def test_a_single_thread_defines_the_goal_now():
    out = L.single_thread("النحو")
    assert out["one_conversation"] is True and out["define_goal_now"] is True


def test_a_single_thread_needs_a_topic():
    assert L.single_thread("")["ok"] is False


def test_the_day_closes_with_one_question():
    out = L.close_day("سؤال واحد")
    assert out["single_item"] is True and out["close_after"] is True


def test_closing_the_day_needs_a_question():
    assert L.close_day("")["ok"] is False


def test_one_check_per_point_avoids_piling_up():
    out = L.check_understanding("النقطة الأولى")
    assert out["one_check_per_point"] is True and out["avoid_piling"] is True


def test_checking_understanding_needs_the_point():
    assert L.check_understanding("")["ok"] is False


def test_the_comparison_names_one_difference_only():
    out = L.compare_with_model("محاولتي", "السؤال")
    assert out["one_difference_only"] is True and out["no_full_redo"] is True


def test_the_comparison_needs_the_attempt():
    assert L.compare_with_model("")["ok"] is False


def test_the_easiest_question_comes_first():
    out = L.easiest_first([{"question": "صعب", "difficulty": 9},
                           {"question": "سهل", "difficulty": 2}])
    assert out["start_with"] == "سهل" and out["gradual"] is True


def test_easiest_first_needs_questions():
    assert L.easiest_first([])["ok"] is False


def test_strict_grading_is_deferred_to_a_steadier_day():
    out = L.defer_strict_grading()
    assert out["defer_grades"] is True and out["no_immediate_frustration"] is True


def test_an_unknown_deferral_mode_is_refused():
    assert L.defer_strict_grading("امتحان")["ok"] is False
