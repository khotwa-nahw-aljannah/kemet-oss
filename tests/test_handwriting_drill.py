from kemet_ext import handwriting_drill as H


def test_script_check_maps_issue_to_fix():
    out = H.script_check(["تباعد"])
    assert out["fixes"][0]["fix"].startswith("تباعد")
    assert H.script_check(["كلام عام"])["ok"] is False


def test_script_check_unknown_rule():
    assert H.script_check(["حجم"], "غريب")["ok"] is False
    assert H.script_check(["حجم"], "حجم")["ok"] is True


def test_copy_drill_reports_missing_words():
    out = H.copy_drill("الحمد لله رب العالمين", "الحمد لله رب")
    assert out["missing"] == ["العالمين"]


def test_copy_drill_needs_both_texts():
    assert H.copy_drill("", "نص")["ok"] is False
    assert H.copy_drill("نص", "")["ok"] is False


def test_compare_samples_needs_two_dated_samples():
    assert H.compare_samples([{"date": "2026-12-01", "score": 5}])["ok"] is False
    out = H.compare_samples([{"date": "2026-12-10", "score": 7},
                             {"date": "2026-12-01", "score": 5}])
    assert out["change"] == 2 and "تحسّن" in out["verdict"]


def test_daily_writing_requires_dates():
    assert H.daily_writing([{"text": "كتبت" }])["ok"] is False
    out = H.daily_writing([{"date": "2026-12-14", "text": "كلمة " * 10}])
    assert out["entries"][0]["words"] == 10
