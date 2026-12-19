"""حارس الأمانة: طلب التأكيد بياخد سطر «متقولش أكيد من غير مصدر»."""

from app.brain import certainty_guard


def test_asking_if_i_am_sure_is_detected():
    assert certainty_guard.asks_certainty("إنت متأكد إن ده كلام كتاب الوزارة؟") is True
    assert certainty_guard.asks_certainty("Are you sure that's from the textbook?") is True


def test_a_plain_question_is_not_a_certainty_ask():
    assert certainty_guard.hint_for("اشرحلي الرابطة التساهمية") == ""


def test_the_hint_forbids_claiming_certainty():
    hint = certainty_guard.hint_for("مضمون؟")

    assert "أكيد" in hint
    assert "على حد علمي" in hint or "مش متأكد" in hint


def test_the_authority_hint_forbids_agreeing_before_evidence():
    from app.brain import authority

    hint = authority.hint_for("المدرس قال إن الإجابة كذا")

    assert "ممنوع توافق" in hint
    assert "صورة الصفحة" in hint
