from kemet_ext import readiness_forecast as F














def test_the_confidence_range_uses_the_previous_scores():
    out = F.confidence_range([60, 75, 90], ["ضغط الوقت"])
    assert out["low"] == 60 and out["high"] == 90 and out["wide"] is True
    assert out["label_as_forecast"] is True


def test_a_narrow_range_is_not_wide():
    out = F.confidence_range([70, 72, 74])
    assert out["wide"] is False and out["spread"] == 4.0


def test_a_range_needs_scores():
    assert F.confidence_range([])["ok"] is False


def test_the_gap_between_confidence_and_result_is_computed():
    out = F.self_confidence_gap(
        [{"lesson": "النحو", "confidence": 90}],
        [{"lesson": "النحو", "score": 50}])
    assert out["rows"][0]["gap"] == 40.0 and out["start_with"] == "النحو"


def test_a_small_gap_is_not_overconfidence():
    out = F.self_confidence_gap([{"lesson": "نحو", "confidence": 60}], [{"lesson": "نحو", "score": 55}])
    assert out["overconfident"] == [] and out["start_with"] is None


def test_the_gap_check_needs_both_sides():
    assert F.self_confidence_gap([], [])["ok"] is False


def test_long_term_memory_compares_old_and_new_samples():
    out = F.long_term_memory([
        {"unit": "قديمة", "retention": 60, "days": 45},
        {"unit": "حديثة", "retention": 90, "days": 5}])
    assert out["old_avg"] == 60.0 and out["new_avg"] == 90.0 and out["drop"] == -30.0


def test_long_term_memory_needs_two_samples():
    assert F.long_term_memory([{"unit": "أ", "retention": 60, "days": 5}])["ok"] is False
