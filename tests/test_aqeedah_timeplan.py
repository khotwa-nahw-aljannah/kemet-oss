from kemet_ext import aqeedah_timeplan as A


def test_a_strong_material_needs_consolidation():
    out = A.classify_material("النحو", 80)
    assert out["kind"] == "تثبيت"


def test_a_weak_material_needs_building():
    out = A.classify_material("البلاغة", 40)
    assert out["kind"] == "بناء"


def test_a_material_needs_a_valid_mastery():
    assert A.classify_material("نحو", 140)["ok"] is False


def test_the_time_split_prefers_building_weak_materials():
    out = A.time_split([{"material": "نحو", "mastery": 85}, {"material": "بلاغة", "mastery": 30}])
    assert out["build_share"] == 0.5 and out["build_first"] is True


def test_the_split_needs_materials():
    assert A.time_split([])["ok"] is False


def test_priorities_put_the_highest_impact_task_first():
    out = A.priority_list([
        {"task": "مراجعة النحو", "marks": 20, "mastery": 80},
        {"task": "بناء البلاغة", "marks": 50, "mastery": 30}])
    assert out["top"] == "بناء البلاغة" and out["by_impact"] is True


def test_priorities_need_tasks():
    assert A.priority_list([])["ok"] is False


def test_the_daily_plan_puts_the_top_task_first():
    out = A.daily_plan(["بناء البلاغة", "مراجعة النحو"], 60)
    assert out["plan"][0]["task"] == "بناء البلاغة"
    assert out["highest_impact_first"] is True


def test_a_plan_without_time_is_refused():
    assert A.daily_plan(["مهمة"], 2)["ok"] is False


def test_the_exam_time_is_split_between_essay_and_mcq():
    out = A.essay_vs_mcq_time([20, 25], [2, 2, 2], 120)
    assert out["essay_share"] > 0.8 and out["per_section_countdown"] is True


def test_the_split_needs_total_exam_time():
    assert A.essay_vs_mcq_time([20], [2], 0)["ok"] is False


def test_the_split_needs_previous_attempts():
    assert A.essay_vs_mcq_time([], [], 120)["ok"] is False
