from kemet_ext import handwriting_clarity as H


def test_a_readable_line_scores_above_the_threshold():
    out = H.line_readability(7.5, 2)
    assert out["readable"] is True and out["needs_practice"] is False


def test_a_low_score_needs_practice():
    out = H.line_readability(4, 1)
    assert out["needs_practice"] is True


def test_a_score_outside_the_range_is_refused():
    assert H.line_readability(11, 1)["ok"] is False


def test_readability_needs_at_least_one_sample():
    assert H.line_readability(6, 0)["ok"] is False


def test_even_spacing_passes():
    out = H.word_spacing([1.5, 1.6, 1.4])
    assert out["even"] is True and out["too_tight"] is False


def test_uneven_spacing_is_caught():
    out = H.word_spacing([0.4, 3.0, 1.2])
    assert out["even"] is False


def test_tight_spacing_is_flagged():
    out = H.word_spacing([0.5, 0.6])
    assert out["too_tight"] is True


def test_confusable_letters_in_the_same_group_are_flagged():
    out = H.confusable_letters("بيت ثابت")
    assert out["practice_needed"] is True and ["ب", "ت", "ث"] in out["confusable_groups"]


def test_a_line_without_confusables_passes():
    out = H.confusable_letters("محمد")
    assert out["practice_needed"] is False


def test_confusable_letters_need_text():
    assert H.confusable_letters("")["ok"] is False


def test_dotted_letters_are_counted():
    out = H.arabic_dots("بيت")
    assert out["dotted_letters"] == 3 and out["check_points"] is True


def test_dots_need_text():
    assert H.arabic_dots("")["ok"] is False


def test_a_high_read_ratio_is_clear():
    out = H.readable_from_distance(18, 20, 60)
    assert out["clear"] is True and out["distance_cm"] == 60


def test_a_low_read_ratio_is_not_clear():
    out = H.readable_from_distance(9, 20)
    assert out["clear"] is False


def test_reading_more_words_than_exist_is_refused():
    assert H.readable_from_distance(30, 20)["ok"] is False


def test_speed_is_reported_per_minute():
    out = H.writing_speed(120, 60)
    assert out["letters_per_minute"] == 120.0
    assert out["speed_alone_is_not_quality"] is True


def test_zero_seconds_is_refused():
    assert H.writing_speed(10, 0)["ok"] is False


def test_words_are_tested_without_context():
    out = H.words_out_of_context(["بيت", "بنت"])
    assert out["ask_without_context"] is True and len(out["words"]) == 2


def test_one_word_is_not_enough_for_the_blind_test():
    assert H.words_out_of_context(["بيت"])["ok"] is False


def test_a_blind_read_is_recorded():
    out = H.read_without_knowing("الإجابة مكتوبة", True)
    assert out["blind_read"] is True and out["guessed_correctly"] is True


def test_a_blind_read_needs_written_text():
    assert H.read_without_knowing("")["ok"] is False
