"""حارس الفتوى مايخطفش أسئلة المواد (١٦ ديسمبر ٢٠٢٦)."""

from app.brain import fatwa_guard


def test_year_and_sheikh_name_are_not_a_ruling_question():
    q = "وُلد الشيخ المراغي بالمَراغة - جرجا محافظة سوهاج في التاسع من مارس سنة:"
    assert fatwa_guard.is_ruling_question(q) is False


def test_school_subject_wins_over_ruling_words():
    assert fatwa_guard.is_ruling_question("الواقي الذكري يمنع الحمل لأنه:") is False
    assert fatwa_guard.is_ruling_question("أعرب: نجح الطالبُ.") is False


def test_real_fiqh_questions_still_routed():
    assert fatwa_guard.is_ruling_question("ما حكم صلاة الجماعة؟") is True
    assert fatwa_guard.is_ruling_question("هل يجوز التدخين؟") is True
