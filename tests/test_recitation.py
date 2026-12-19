from kemet_ext import recitation as C


def test_a_mid_text_start_is_chosen_when_none_is_given():
    out = C.reverse_recall("العلم نور والجهل ظلام والناس مختلفون")
    assert out["mid_text_start"] is True


def test_a_given_start_phrase_must_exist_in_the_text():
    assert C.reverse_recall("نص محفوظ", "غير موجود")["ok"] is False


def test_hints_decrease_with_each_attempt_until_none():
    out = C.graded_recitation(3)
    assert out["hints"] == 0 and out["no_hints"] is True


def test_the_first_attempt_gets_hints():
    out = C.graded_recitation(1)
    assert out["hints"] == 2 and out["reduce_each_try"] is True


def test_an_invalid_attempt_number_is_refused():
    assert C.graded_recitation(0)["ok"] is False
