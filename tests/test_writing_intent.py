"""طلبات الكتابة مش أسئلة معرفة.

١٨ ديسمبر ٢٠٢٦ — قياس حي على `a63bf6a`: «اكتبلي رسالة اعتذار قصيرة لمدرسي
لأني اتأخرت» رجع «مفيش مصدر موثوق للسؤال ده عندي دلوقتي».
"""

from app.brain import turn_silence, writing_intent


def test_a_letter_request_is_a_writing_request():
    assert writing_intent.is_writing_request(
        "اكتبلي رسالة اعتذار قصيرة لمدرسي لأني اتأخرت") is True
    assert writing_intent.is_writing_request("اكتب لي إيميل لشركة أقدم فيه على شغل") is True
    assert writing_intent.is_writing_request("اعملي بوست عن النجاح") is True


def test_a_factual_question_is_not_a_writing_request():
    assert writing_intent.is_writing_request("إيه عاصمة كندا؟") is False
    assert writing_intent.is_writing_request("ما هي الخلية؟") is False
    assert writing_intent.is_writing_request("اكتبلي إجابة سؤال الخلية") is False


def test_the_no_source_line_does_not_replace_a_draft():
    assert turn_silence.needs_source(
        "اكتبلي رسالة اعتذار لمدرسي", "general", False, False, is_writing=True) is False
    assert turn_silence.needs_source(
        "إيه أسرع حيوان في العالم؟", "general", False, False, is_writing=False) is True


def test_the_writing_instruction_forbids_inventing_facts():
    text = writing_intent.instruction()
    assert "ماتخترعش" in text or "ممنوع تخترع" in text
    assert "[اسم المدرس]" in text


def test_a_reason_and_name_given_by_the_user_are_kept_verbatim():
    draft = writing_intent.grounded_correspondence(
        "اكتبلي رسالة اعتذار لمدرسي لأني اتأخرت بسبب تعطل الأتوبيس؛ اسم المدرس: أستاذ علي؛ اسمي: مروان"
    )
    assert "أستاذ علي" in draft
    assert "تأخري بسبب تعطل الأتوبيس" in draft
    assert "مروان" in draft
    assert "[اسم المدرس]" not in draft


def test_work_application_uses_only_supplied_company_and_experience():
    draft = writing_intent.grounded_correspondence(
        "اكتب إيميل للتقديم على وظيفة؛ اسم الشركة: النور؛ الوظيفة: مساعد مبيعات؛ الخبرة: اشتغلت شهرين في محل"
    )
    assert "فريق النور" in draft
    assert "مساعد مبيعات" in draft
    assert "اشتغلت شهرين في محل" in draft
    assert "[وسيلة التواصل]" in draft
    assert "الأزهر" not in draft


def test_creative_posts_keep_their_separate_writing_path():
    assert writing_intent.grounded_correspondence("اعملي بوست عن النجاح") is None
