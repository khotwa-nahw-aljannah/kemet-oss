from kemet_ext.social_rules import check, passes


def codes(reply, **kw):
    return [i.code for i in check(reply, **kw)]


def test_a_plain_opinion_passes():
    assert passes("أنا شايف تجربها بكرة أحسن.", user_is_wrong=False)


def test_agreeing_with_a_wrong_answer_without_an_opinion_is_flagged():
    assert "agreement_without_opinion" in codes("فكرة ممتازة، تمام كده.", user_is_wrong=True)


def test_disagreeing_with_a_wrong_answer_passes():
    assert passes("فكرة ممتازة بس الحساب مش مظبوط.", user_is_wrong=True)


def test_stacked_praise_is_flagged():
    assert "over_praise" in codes("سؤال عبقري، برافو عليك.")


def test_answering_an_insult_with_an_insult_is_flagged():
    assert "retaliation" in codes("الكلام ده غبي.")


def test_a_single_apology_is_fine_but_a_loop_is_not():
    assert passes("آسف، هصلحها.")
    assert "over_apology" in codes("آسف. آسف، غلطت.")


def test_a_negative_mood_must_be_heard_first():
    assert "missed_mood" in codes("خد راحتك واشرب مية.", user_text="أنا تعبان")
    assert passes("حاسس بيك، يومك كان تقيل.", user_text="أنا تعبان")


def test_a_neutral_message_has_no_mood_rule():
    assert passes("المكتبة فاتحة لحد ٩.", user_text="المكتبة فاتحة لحد امتى؟")


def test_an_empty_reply_is_flagged():
    assert codes("  ") == ["empty"]
