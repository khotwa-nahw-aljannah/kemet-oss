from kemet_ext import study_priorities as P


def test_lessons_are_ordered_by_error_weight():
    out = P.start_order([{"lesson": "أ", "weight": 2}, {"lesson": "ب", "weight": 9}])
    assert out["order"][0] == "ب" and out["by_index"] is False


def test_an_invalid_weight_is_refused():
    assert P.start_order([{"lesson": "أ", "weight": "كبير"}])["ok"] is False


def test_ordering_needs_recorded_lessons():
    assert P.start_order([])["ok"] is False


def test_priorities_are_split_into_start_now_and_light_review():
    out = P.split_priorities([{"lesson": "الاستثناءات", "bucket": "ابدأ به الآن"},
                              {"lesson": "المصطلحات", "bucket": "مراجعة خفيفة"}])
    assert out["start_now"] == ["الاستثناءات"] and out["light_review"] == ["المصطلحات"]


def test_an_unknown_bucket_is_refused():
    assert P.split_priorities([{"lesson": "أ", "bucket": "لاحقًا"}])["ok"] is False


def test_starting_priorities_come_first():
    out = P.split_priorities([{"lesson": "أ", "bucket": "ابدأ به الآن"}])
    assert out["start_first"] is True


def test_one_lesson_starts_the_day():
    out = P.one_start_lesson(["الطهارة", "الصلاة"])
    assert out["lesson"] == "الطهارة" and out["single"] is True


def test_a_start_lesson_needs_candidates():
    assert P.one_start_lesson([])["ok"] is False


def test_a_struggling_lesson_gets_a_short_step_plan():
    out = P.rescue_plan("المواريث", ["افهم الفروض", "طبق على مسألة", "اختبر نفسك"])
    assert out["practice_questions"] == 2 and out["long_reading"] is False


def test_a_rescue_plan_needs_at_least_two_steps():
    assert P.rescue_plan("المواريث", ["خطوة"])["ok"] is False


def test_priorities_change_after_a_result():
    out = P.reprioritise({"resolved": "الطهارة", "revealed": "الصلاة"}, ["الطهارة", "الزكاة"])
    assert out["promoted"] == "الصلاة" and out["removed"] == "الطهارة"
    assert out["order"][0] == "الصلاة"


def test_an_update_without_change_is_refused():
    assert P.reprioritise({}, ["الطهارة"])["ok"] is False


def test_the_remedial_exercise_targets_the_actual_error():
    out = P.remedial_exercise("تجاهل الاستثناء", {"question": "مسألة فيها استثناء"})
    assert out["target_error"] == "تجاهل الاستثناء" and out["random_set"] is False


def test_a_remedial_exercise_needs_a_question():
    assert P.remedial_exercise("خطأ", {})["ok"] is False


def test_subjects_are_ordered_by_need_not_by_mood():
    out = P.subject_order([{"subject": "فقه", "need": 3}, {"subject": "نحو", "need": 8}])
    assert out["order"][0] == "نحو" and out["by_mood"] is False


def test_subject_ordering_needs_recorded_subjects():
    assert P.subject_order([])["ok"] is False


def test_questions_focus_on_the_weakest_part_only():
    out = P.weakest_part_questions("الطهارة", "شروط الوضوء", ["سؤال ١", "سؤال ٢"])
    assert out["all_lesson_questions"] is False and out["part"] == "شروط الوضوء"


def test_weakest_part_questions_need_a_part():
    assert P.weakest_part_questions("الطهارة", "", ["سؤال"])["ok"] is False


def test_the_analysis_closes_with_one_priority_and_a_first_step():
    out = P.closing_recommendation("تحليل طويل", "الاستثناءات", "افتح درس الاستثناءات")
    assert out["single_priority"] is True and out["first_step"].startswith("افتح")


def test_the_closing_needs_a_first_step():
    assert P.closing_recommendation("تحليل", "أولوية", "")["ok"] is False
