"""صوت التطبيق مايقولش «كتب نحو» لواحد سأل عن تذكرة قطار.

١٧ ديسمبر ٢٠٢٦ — قرار الوالد: نصف العمل في «التطبيق مساعد مذاكرة» هو الصوت.
"""
from app.brain import identity, rag_chat


def test_the_refusal_names_a_subject_only_for_a_school_question():
    school = rag_chat.no_passage_refusal("نحو", school=True)
    general = rag_chat.no_passage_refusal("نحو", school=False)
    assert "كتب نحو" in school
    assert "كتب نحو" not in general
    assert "المصادر" in general


def test_the_identity_rule_does_not_ask_for_a_page_from_every_answer():
    text = identity.IDENTITY
    # القاعدة القديمة كانت: «مصدر + رقم صفحة» على أي جواب.
    assert "ولو مفيش مصدر قول «ده من معرفتي العامة مش من المنهج»" not in text
    assert "مفيش رقم" in text and "معرفتي العامة" in text
