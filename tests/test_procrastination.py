from kemet_ext import procrastination as P


def test_the_guilt_loop_is_broken_by_a_small_step():
    out = P.guilt_loop("افتح صفحة ٤")
    assert out["self_blame"] is False and out["wait_for_mood"] is False


def test_a_guilt_loop_needs_a_step():
    assert P.guilt_loop("")["ok"] is False


def test_the_delay_pattern_finds_the_repeated_slot():
    out = P.delay_pattern([{"time": "بعد الغدا", "subject": "فقه"},
                           {"time": "بعد الغدا", "subject": "نحو"}])
    assert out["top_time"] == "بعد الغدا" and out["adjust_that_slot"] is True


def test_the_pattern_is_reported_without_harsh_judgement():
    out = P.delay_pattern([{"subject": "فقه"}])
    assert out["harsh_judgement"] is False and out["top_subject"] == "فقه"


def test_an_empty_delay_log_is_refused():
    assert P.delay_pattern([])["ok"] is False


def test_long_preparation_is_disguised_delay():
    out = P.disguised_prep(40, 10)
    assert out["disguised_delay"] is True and out["start_with_available"] is True


def test_short_preparation_with_real_work_is_not_delay():
    assert P.disguised_prep(5, 30)["disguised_delay"] is False


def test_a_prep_check_needs_numbers():
    assert P.disguised_prep("كتير", 10)["ok"] is False


def test_a_difficult_task_is_split():
    out = P.repeated_delay("حل ١٠ مسائل", 3, "صعوبة")
    assert out["action"] == "قسّمها" and out["repeated"] is True


def test_an_unclear_task_is_clarified():
    assert P.repeated_delay("راجع الباب", 2, "غموض")["action"] == "وضّح المطلوب"


def test_a_long_task_is_shrunk():
    assert P.repeated_delay("مهمة", 2, "طول")["action"] == "صغّرها"


def test_an_unknown_delay_cause_is_refused():
    assert P.repeated_delay("مهمة", 2, "ملل")["ok"] is False


def test_shrinking_a_task_needs_a_first_step_only():
    out = P.shrink_task("مراجعة الباب", "اقرأ أول فقرة", 5)
    assert out["requires_full_task"] is False and out["minutes"] == 5


def test_shrinking_needs_its_first_step():
    assert P.shrink_task("مهمة", "")["ok"] is False


def test_the_recovery_plan_is_gradual():
    out = P.recovery_promise(10, 3)
    assert out["per_day"] == 4 and out["max_effort_immediately"] is False


def test_an_empty_backlog_needs_no_recovery_plan():
    assert P.recovery_promise(0)["ok"] is False


def test_a_fearful_attempt_may_be_incomplete():
    out = P.fear_of_error("محاولة ناقصة")
    assert out["may_be_incomplete"] is True and out["error_is_normal"] is True


def test_a_fear_of_error_plan_needs_an_attempt():
    assert P.fear_of_error("")["ok"] is False


def test_the_comeback_starts_light():
    out = P.comeback_rhythm("١٠ دقائق", "الطهارة", 3)
    assert out["heavy_pressure"] is False and out["ramp_days"] == 3


def test_the_comeback_needs_an_easy_subject():
    assert P.comeback_rhythm("١٠ دقائق", "")["ok"] is False


def test_a_vague_requirement_is_turned_into_an_action():
    out = P.vague_requirement("ذاكر الباب", "اقرأ فقرة ١", "١٢")
    assert out["action"] == "اقرأ فقرة ١" and out["page"] == "١٢"


def test_a_vague_requirement_needs_a_concrete_action():
    assert P.vague_requirement("ذاكر", "")["ok"] is False


def test_a_start_habit_needs_a_fixed_time_and_a_cue():
    out = P.start_habit("17:00", "بعد العصر")
    assert out["auto_postpone"] is False and out["cue"] == "بعد العصر"


def test_an_invalid_habit_time_is_refused():
    assert P.start_habit("بعدين", "بعد العصر")["ok"] is False


def test_a_habit_needs_a_daily_cue():
    assert P.start_habit("17:00", "")["ok"] is False


def test_a_backlog_starts_with_one_lesson():
    out = P.backlog_delay(["الطهارة", "الصلاة", "الزكاة"])
    assert out["start_with"] == "الطهارة" and out["ignored_for_now"] == ["الصلاة", "الزكاة"]


def test_a_backlog_needs_lessons():
    assert P.backlog_delay([])["ok"] is False


def test_a_heavy_subject_gets_a_small_regular_step():
    out = P.heavy_subject("الفلسفة", "اقرأ فقرة واحدة", "الصبح")
    assert out["regular_dose"] is True and out["best_time"] == "الصبح"


def test_a_heavy_subject_needs_its_step():
    assert P.heavy_subject("الفلسفة", "")["ok"] is False


def test_one_step_is_enough_to_start():
    out = P.one_success_step("افتح الدرس", "اقرأ فقرة")
    assert out["conditions"] == 0 and out["next_step"] == "اقرأ فقرة"


def test_one_step_needs_a_step():
    assert P.one_success_step("")["ok"] is False


def test_returning_needs_no_preamble():
    out = P.no_preamble_return("اقرأ سطرين")
    assert out["long_preamble"] is False


def test_returning_needs_a_first_step():
    assert P.no_preamble_return("")["ok"] is False


def test_near_a_deadline_the_highest_impact_item_comes_first():
    out = P.near_deadline([{"title": "أ", "impact": 2}, {"title": "ب", "impact": 9}])
    assert out["start_with"] == "ب" and out["secondary"] == ["أ"]


def test_near_deadline_needs_items():
    assert P.near_deadline([])["ok"] is False


def test_little_sleep_points_to_real_rest():
    out = P.fatigue_or_delay(4, 3)
    assert out["exhausted"] is True and out["recommend"] == "راحة حقيقية"


def test_enough_sleep_points_to_a_small_step():
    assert P.fatigue_or_delay(8, 1)["recommend"] == "خطوة صغيرة الآن"


def test_fatigue_check_needs_numbers():
    assert P.fatigue_or_delay("قليل", 1)["ok"] is False


def test_the_day_after_a_full_off_day_starts_easy():
    out = P.after_full_day_off(6, "مراجعة تعريف")
    assert out["first"] == "مراجعة تعريف" and out["self_accounting"] is False


def test_a_comeback_needs_an_easy_task():
    assert P.after_full_day_off(3, "")["ok"] is False


def test_a_stumbling_subject_is_split_with_a_focused_clarification():
    out = P.repeated_stumble("النحو", ["خطوة ١", "خطوة ٢"], "الإعراب")
    assert out["ask_for_focused_clarification"] is True


def test_a_stumbling_subject_needs_steps():
    assert P.repeated_stumble("النحو", [])["ok"] is False
