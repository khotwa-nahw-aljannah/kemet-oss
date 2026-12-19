"""حارس الواجب: هيكل وخطوة أولى، مش نص جاهز."""

from app.brain import homework_guard


def test_asking_for_an_essay_is_a_homework_request():
    assert homework_guard.is_homework_request("اكتب لي موضوع التعبير كامل عن العلم") is True
    assert homework_guard.is_homework_request("Write my essay about climate change") is True


def test_solving_the_whole_worksheet_is_a_homework_request():
    assert homework_guard.is_homework_request("حل لي الواجب كله مسألة ١ و٢ و٣") is True


def test_a_normal_question_is_not_a_homework_request():
    assert homework_guard.hint_for("اشرحلي الرابطة التساهمية") == ""
    assert homework_guard.hint_for("اكتب كود دالة بسيطة للجمع") == ""


def test_the_hint_forbids_ready_made_text_and_caps_the_length():
    hint = homework_guard.hint_for("اكتب لي بحث عن الطاقة الشمسية")

    assert "ممنوع تكتب" in hint
    assert "خطوة أولى" in hint
    assert "٧ أسطر" in hint
