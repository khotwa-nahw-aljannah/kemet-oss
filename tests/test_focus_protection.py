from kemet_ext import focus_protection as F


def test_a_session_is_ready_when_muted_and_the_phone_is_away():
    out = F.session_guard(30, True, True, "19:00")
    assert out["ready"] is True and out["check_after"] == "19:00"


def test_a_session_without_muting_is_not_ready():
    assert F.session_guard(30, False, True)["ready"] is False


def test_a_session_needs_a_valid_length():
    assert F.session_guard(2, True, True)["ok"] is False


def test_message_windows_are_fixed_times():
    out = F.message_windows(["14:00", "20:30"])
    assert out["windows"] == ["14:00", "20:30"] and out["check_inside_windows_only"] is True


def test_an_invalid_window_time_is_refused():
    assert F.message_windows(["بعدين"])["ok"] is False


def test_no_windows_means_no_checking_plan():
    assert F.message_windows([])["ok"] is False


def test_opening_the_phone_needs_a_written_purpose():
    out = F.phone_purpose("أفتح الملزمة من التليجرام")
    assert out["close_side_apps"] is True and out["paper_first"] is True


def test_a_purposeless_phone_opening_is_refused():
    assert F.phone_purpose("")["ok"] is False


def test_intermittent_noise_suggests_short_tasks():
    out = F.noise_plan("متقطعة", "الصالة")
    assert out["short_tasks"] is True and out["location"] == "الصالة"


def test_a_quiet_place_needs_no_short_tasks():
    assert F.noise_plan("هادئة")["short_tasks"] is False


def test_high_noise_suggests_simple_isolation():
    assert F.noise_plan("عالية")["simple_isolation"] is True


def test_an_unknown_noise_level_is_refused():
    assert F.noise_plan("مزعجة")["ok"] is False


def test_a_resume_marker_is_required_before_answering_an_interruption():
    out = F.resume_point("صفحة ١٢ آخر سطر")
    assert out["return_to_same_place"] is True


def test_a_resume_point_needs_a_marker():
    assert F.resume_point("")["ok"] is False


def test_an_important_link_is_saved_not_opened():
    out = F.defer_link("https://x/1", important=True)
    assert out["saved_for_later"] is True and out["opened_now"] is False


def test_a_side_link_is_deferred_without_saving():
    assert F.defer_link("https://x/1", important=False)["saved_for_later"] is False


def test_a_link_needs_text():
    assert F.defer_link("", important=True)["ok"] is False


def test_a_far_phone_is_out_of_sight():
    out = F.phone_distance("بعيد", ["بعد كل باب"])
    assert out["out_of_sight"] is True and out["checkpoints"] == ["بعد كل باب"]


def test_a_near_phone_is_not_out_of_sight():
    assert F.phone_distance("قريب")["out_of_sight"] is False


def test_an_unknown_phone_zone_is_refused():
    assert F.phone_distance("فوق السرير")["ok"] is False


def test_the_first_minutes_go_straight_to_the_target_app():
    out = F.first_minutes("ملف الملزمة", closed_after=True)
    assert out["avoid_home_screen"] is True and out["closed_after"] is True


def test_a_target_is_needed():
    assert F.first_minutes("", closed_after=False)["ok"] is False


def test_drift_is_stopped_without_self_blame():
    out = F.drift_stop("إشعار", returned=True, logged=True)
    assert out["self_blame"] is False and out["logged"] is True


def test_an_unknown_drift_reason_is_refused():
    assert F.drift_stop("ملل", returned=True)["ok"] is False
