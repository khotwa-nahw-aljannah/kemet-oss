from kemet_ext import exam_sim_errorlog as X


def test_error_filters_remember_the_last_filter():
    out = X.error_filters("فقه", "العبادات", "مرتفع")
    assert out["remember_last"] is True


def test_an_unknown_severity_is_refused():
    assert X.error_filters(severity="خطير")["ok"] is False


def test_filters_need_at_least_one_criterion():
    assert X.error_filters()["ok"] is False


def test_the_first_attempt_is_flagged_when_no_previous_exists():
    out = X.compare_attempts("محاولة أولى")
    assert out["first_attempt"] is True


def test_two_attempts_are_shown_side_by_side():
    out = X.compare_attempts("محاولة ثانية", "محاولة أولى")
    assert out["show_side_by_side"] is True and out["changed"] is True


def test_a_personal_note_short_enough_shows_first_next_time():
    out = X.personal_note("ERR-1", "أراجع الفاعل قبل الإعراب")
    assert out["show_first_next_review"] is True and out["short"] is True


def test_a_note_needs_an_error_id():
    assert X.personal_note("")["ok"] is False


def test_error_patterns_name_the_top_pattern_per_material():
    out = X.error_patterns([
        {"pattern": "مقالي", "material": "فقه"},
        {"pattern": "مقالي", "material": "فقه"},
        {"pattern": "اختيار من متعدد", "material": "فقه"}])
    assert out["top_pattern"]["فقه"] == "مقالي"


def test_an_invalid_pattern_record_is_refused():
    assert X.error_patterns([{"pattern": "شفوي", "material": "فقه"}])["ok"] is False


def test_accuracy_improves_when_errors_drop():
    out = X.accuracy_improvement(60, 25)
    assert out["improvement"] == 35.0 and out["improved"] is True


def test_a_rare_error_in_a_strong_material_is_an_alert():
    out = X.rare_error("النحو", 90)
    assert out["rare"] is True and out["label"] == "خطأ تفريط"


def test_an_expected_error_is_not_an_alert():
    out = X.rare_error("النحو", 90, True)
    assert out["rare"] is False


def test_a_rare_error_needs_a_material():
    assert X.rare_error("")["ok"] is False
