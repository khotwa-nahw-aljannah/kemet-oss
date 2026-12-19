from kemet_ext import day_schedule as D


def test_day_plan_totals_minutes():
    out = D.day_plan([{"name": "مذاكرة", "minutes": 60}, {"name": "راحة", "minutes": 15}])
    assert out["total_minutes"] == 75
    assert D.day_plan([{"name": "x", "minutes": -5}])["ok"] is False


def test_lost_time_reports_reasons():
    out = D.lost_time(120, 90, ["مكالمة"])
    assert out["lost"] == 30 and out["reasons"] == ["مكالمة"]
    assert "بلوم" in out["rule"]


def test_lost_time_asks_for_reason():
    out = D.lost_time(120, 90)
    assert out["lost"] == 30 and "السبب" in out["verdict"]


def test_transitions_flags_tight_gaps():
    out = D.transitions_plan([{"name": "حصة ١", "gap_minutes": 2},
                              {"name": "حصة ٢", "gap_minutes": 10}])
    assert out["tight"] == ["حصة ١"]


def test_breaks_schedule_places_breaks():
    out = D.breaks_schedule(120, 10, 45)
    assert out["breaks_at"] == [45, 90] and out["total_break"] == 20
    assert D.breaks_schedule(0)["ok"] is False


def test_energy_map_names_deep_work_periods():
    out = D.energy_map([{"period": "صباح", "level": "عالي"},
                        {"period": "بعد الأكل", "level": "منخفض"}])
    assert out["deep_work"] == ["صباح"]
    assert D.energy_map([{"period": "x", "level": "غريب"}])["ok"] is False


def test_lesson_time_adds_questions():
    out = D.lesson_time(20, 5, 3)
    assert out["total"] == 35


def test_lesson_days_flags_crowded_day():
    lessons = [{"lesson": f"درس {i}", "day": "السبت"} for i in range(5)]
    assert D.lesson_days(lessons)["crowded"] == ["السبت"]


def test_emergency_day_keeps_minimum():
    out = D.emergency_day("تعب شديد")
    assert out["ok"] is True and out["items"]
    assert D.emergency_day("")["ok"] is False
