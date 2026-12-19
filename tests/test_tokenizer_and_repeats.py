"""التوكنيزر العربي، السقوف بالطبقة، وإعادة الإرسال مقابل إعادة الصياغة."""

from app.brain import input_caps, repeat_detector, tokenizer


def test_arabic_costs_more_tokens_than_latin_for_the_same_length():
    arabic = "ا" * 100
    latin = "a" * 100

    assert tokenizer.estimate(arabic) > tokenizer.estimate(latin) * 2


def test_the_old_estimate_was_three_chars_per_token():
    """السؤال العربي الطويل: التقدير القديم كان بيقلّله للضعف تقريبًا."""
    question = "اشرحلي الفرق بين الحال والمفعول به في الدرس ده بالتفصيل"

    old = (len(question) + 2) // 3
    assert tokenizer.estimate(question) > old * 1.5


def test_an_empty_text_is_zero_tokens():
    assert tokenizer.estimate("") == 0
    assert tokenizer.estimate(None) == 0


def test_newlines_cost_tokens():
    assert tokenizer.estimate("ا\nا\nا") > tokenizer.estimate("ااا")


def test_the_tier_caps_are_ordered():
    assert input_caps.cap_for("classify") < input_caps.cap_for("chat")
    assert input_caps.cap_for("chat") < input_caps.cap_for("retrieval")
    assert input_caps.cap_for("retrieval") < input_caps.cap_for("deep")


def test_the_cap_never_exceeds_the_model_window():
    cap = input_caps.cap_for("retrieval", window=8_000, max_output=2_000)

    assert cap <= 8_000 - 2_000


def test_deep_takes_sixty_percent_of_the_window():
    assert input_caps.cap_for("deep", window=100_000, max_output=2_000) == 60_000


def test_a_short_arabic_question_passes_the_chat_cap():
    assert input_caps.over("اشرحلي درس النحو", "chat") is False


def test_a_huge_arabic_question_breaks_the_classify_cap():
    assert input_caps.over("ا" * 2_000, "classify") is True


def test_tashkeel_and_tatweel_are_ignored():
    assert (repeat_detector.normalise_arabic("الْحَالُ مَنْصُوبٌ")
            == repeat_detector.normalise_arabic("الحال منصوب"))
    assert (repeat_detector.normalise_arabic("الحـــال")
            == repeat_detector.normalise_arabic("الحال"))


def test_alef_ya_and_ta_marbuta_are_unified():
    assert repeat_detector.normalise_arabic("أحمد") == repeat_detector.normalise_arabic("احمد")
    assert repeat_detector.normalise_arabic("إسلام") == repeat_detector.normalise_arabic("اسلام")
    assert repeat_detector.normalise_arabic("مدرسة") == repeat_detector.normalise_arabic("مدرسه")
    assert repeat_detector.normalise_arabic("على") == repeat_detector.normalise_arabic("علي")


def test_reordering_the_sentence_is_caught_by_jaccard():
    left = "الفرق بين الحال والمفعول به"
    right = "بين الحال والمفعول به الفرق"

    assert repeat_detector.jaccard(left, right) >= repeat_detector.JACCARD_THRESHOLD
    assert repeat_detector.is_stuck([{"role": "user", "text": left}] * 2, right) is True


def test_a_short_question_needs_an_exact_match():
    """حارس الطول: النصوص القصيرة الـtrigram مش مستقر عليها."""
    assert repeat_detector._matches("مش فاهم", "مش فاهم") is True
    assert repeat_detector._matches("مش فاهم", "مش فاهمة") is False


def test_three_near_duplicates_in_the_history_are_a_loop():
    history = [{"role": "user", "text": "اشرحلي الفرق بين الحال والمفعول به"}] * 2

    assert repeat_detector.is_stuck(
        history, "اشرحلي الفرق بين الحال والمفعول بيه") is True


def test_two_near_duplicates_are_not_a_loop_yet():
    history = [{"role": "user", "text": "اشرحلي الفرق بين الحال والمفعول به"}]

    assert repeat_detector.is_stuck(
        history, "اشرحلي الفرق بين الحال والمفعول بيه") is False


def test_an_unrelated_question_breaks_the_streak():
    history = [{"role": "user", "text": "اشرحلي الفرق بين الحال والمفعول به"}] * 2

    assert repeat_detector.is_stuck(history, "امتى الامتحان؟") is False


def test_the_same_text_is_maximally_similar():
    assert repeat_detector.similarity("الحال منصوب", "الحال منصوب") == 1.0
