"""كاشف دوران الاستدلال: ردود حقيقية، والحكم من تشابه الجمل والمحتوى الجديد."""
from app.brain import reasoning_loop as loop


def test_a_normal_explanation_is_not_a_loop():
    text = ("الاستعارة تشبيه حُذف أحد طرفيه. في «رأيت أسدًا يخطب» الطرف المحذوف "
            "هو المشبه به. القرينة تمنع المعنى الحقيقي. والنتيجة إن الجملة بلاغية.")

    assert loop.detect(text)["looped"] is False
    assert loop.note(text) == ""


def test_the_same_sentence_repeated_is_caught():
    text = ("الاستعارة تشبيه حُذف أحد طرفيه. الاستعارة تشبيه حُذف أحد طرفيه. "
            "الاستعارة تشبيه حُذف أحد طرفيه.")

    info = loop.detect(text)

    assert info["looped"] is True and info["groups"]
    assert "بيكرر" in loop.note(text)


def test_sentences_that_add_nothing_new_are_caught():
    text = ("الطالب مجتهد في المدرسة الثانوية دائماً. "
            "الطالب مجتهد في المدرسة الثانوية. "
            "في المدرسة الثانوية الطالب مجتهد.")

    info = loop.detect(text)

    assert info["looped"] is True
    assert info["stalled"] >= 2


def test_a_short_reply_is_never_called_a_loop():
    assert loop.detect("أيوه.")["looped"] is False
