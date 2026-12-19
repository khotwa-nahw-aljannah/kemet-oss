from kemet_ext import busy_day_plans as P


def test_a_conflict_marks_the_analysis_uncertain():
    out = P.uncertain_mark(True, "مصدران متعارضان")
    assert out["marked_uncertain"] is True and out["label"] == "غير مؤكد"


def test_no_conflict_needs_no_uncertain_mark():
    assert P.uncertain_mark(False)["marked_uncertain"] is False


def test_a_thin_record_limits_the_analysis():
    out = P.analysis_limit(2)
    assert out["limited"] is True and out["text"]


def test_a_rich_record_has_no_limit_note():
    out = P.analysis_limit(12)
    assert out["limited"] is False and out["text"] is None


def test_an_invalid_record_count_is_refused():
    assert P.analysis_limit(-1)["ok"] is False


def test_a_one_hour_plan_fits_the_budget():
    out = P.hour_plan([{"title": "أ", "minutes": 20}, {"title": "ب", "minutes": 30},
                       {"title": "ج", "minutes": 25}], 60)
    assert out["used_minutes"] == 50 and out["over_budget"] is False
    assert out["plan"][-1]["title"] == "ب"


def test_a_plan_with_no_fitting_task_is_refused():
    assert P.hour_plan([{"title": "طويلة", "minutes": 90}], 60)["ok"] is False


def test_low_energy_after_lessons_means_one_task():
    out = P.after_lessons("18:00", "منخفضة", ["أ", "ب", "ج"])
    assert out["plan"] == ["أ"] and out["postponed"] == ["ب", "ج"]


def test_high_energy_after_lessons_means_three_tasks():
    out = P.after_lessons("18:00", "مرتفعة", ["أ", "ب", "ج", "د"])
    assert len(out["plan"]) == 3


def test_an_unknown_energy_level_is_refused():
    assert P.after_lessons("18:00", "كبيرة", ["أ"])["ok"] is False


def test_a_lost_morning_is_redistributed():
    out = P.redistribute(True, ["أ", "ب", "ج", "د"], 2)
    assert out["redistributed"] is True and out["plan"] == ["أ", "ب"]
    assert out["postponed"] == ["ج", "د"]


def test_a_normal_day_needs_no_redistribution():
    out = P.redistribute(False, ["أ"])
    assert out["redistributed"] is False


def test_redistribution_needs_tasks():
    assert P.redistribute(True, [])["ok"] is False


def test_a_pressed_day_keeps_only_the_top_two():
    out = P.top_two([{"title": "أ", "weight": 2}, {"title": "ب", "weight": 9},
                     {"title": "ج", "weight": 5}])
    assert out["top"] == ["ب", "ج"] and out["rest_deferred"] == ["أ"]


def test_top_two_needs_two_tasks():
    assert P.top_two([{"title": "أ", "weight": 3}])["ok"] is False


def test_the_exam_eve_plan_adds_no_new_material():
    out = P.exam_eve_plan("تسميع الفقه", ["مراجعة الشروط"], "23:00")
    assert out["new_material"] is False and out["sleep_hour"] == "23:00"


def test_an_exam_plan_needs_revision_items():
    assert P.exam_eve_plan("امتحان", [])["ok"] is False


def test_a_quick_task_is_twenty_minutes():
    out = P.twenty_minute_task("مراجعة تعریف")
    assert out["minutes"] == 20 and out["steps"]


def test_a_quick_task_needs_a_title():
    assert P.twenty_minute_task("")["ok"] is False


def test_the_rescue_plan_fits_the_remaining_time():
    out = P.rescue_plan(30, [{"title": "أ", "minutes": 20, "weight": 5},
                             {"title": "ب", "minutes": 15, "weight": 8}])
    assert out["plan"] and out["everything_else_deferred"] is True
    assert out["used_minutes"] <= 30


def test_a_rescue_plan_needs_fitting_tasks():
    assert P.rescue_plan(5, [{"title": "أ", "minutes": 20, "weight": 5}])["ok"] is False


def test_the_nearest_due_task_comes_first():
    out = P.nearest_due([{"title": "أ", "due": "الخميس"}, {"title": "ب", "due": "الأحد"}])
    assert out["first"] == "ب" and out["by_due"] is True


def test_ordering_by_due_needs_dates():
    assert P.nearest_due([{"title": "أ"}])["ok"] is False


def test_an_unknown_due_day_is_refused():
    assert P.nearest_due([{"title": "أ", "due": "بكرة"}])["ok"] is False


def test_a_task_is_shrunk_to_one_opening_step():
    out = P.opening_step("مراجعة الباب كله")
    assert out["single_step"] is True and out["opening_step"]


def test_the_opening_step_can_be_given():
    assert P.opening_step("مهمة", "افتح صفحة ٤")["opening_step"] == "افتح صفحة ٤"


def test_the_five_minute_rule_starts_small():
    out = P.five_minute_rule("مراجعة الفقه")
    assert out["start_minutes"] == 5 and out["extend_after_start"] is True


def test_the_five_minute_rule_needs_a_task():
    assert P.five_minute_rule("")["ok"] is False
