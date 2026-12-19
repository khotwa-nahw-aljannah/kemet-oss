from kemet_ext.voice import issues, passes, split_message, typing_delay


def codes(text, **kw):
    return [i.code for i in issues(text, **kw)]


def test_two_short_lines_pass():
    assert passes("ماشي، هجربها كده.\nلو ظبطت قولي.")


def test_a_service_opener_is_flagged():
    assert "opener" in codes("بالتأكيد، هعمل كده حالاً.")


def test_a_customer_service_closer_is_flagged():
    assert "closer" in codes("سجلت الملاحظة.\nلو محتاج حاجة تانية أنا موجود.")


def test_three_lines_are_too_long():
    assert "too_long" in codes("أول\nتاني\nتالت")


def test_two_questions_are_one_too_many():
    assert "too_many_questions" in codes("إيه رأيك؟ تحب أجرب؟")


def test_raw_markdown_is_flagged():
    assert "raw_markdown" in codes("الخطة **مهمة** قوي.")


def test_an_empty_reply_is_an_issue():
    assert codes("   ") == ["empty"]


def test_typing_delay_grows_with_length_and_stays_bounded():
    short = typing_delay("أيوه")
    long = typing_delay(" ".join(["كلمة"] * 60))
    assert 0.8 <= short < long <= 4.0


def test_a_long_answer_splits_into_two_messages():
    parts = split_message("سطر\n" * 1 + "سطر\nتاني\nتالت\nرابع")
    assert len(parts) == 2 and all(parts)


def test_a_short_answer_stays_one_message():
    assert split_message("سطر واحد") == ["سطر واحد"]
