"""أسلوب الرد: إضافة على البرومبت، والافتراضي ما يغيّرش ولا حرف.

القاعدة اللي الاختبارات دي بتحرسها: أي أسلوب جديد لازم يبان في البرومبت،
والأسلوب الافتراضي لازم يطلع نفس البرومبت القديم بالحرف — عشان أي حساب
قديم ما يتغيرش سلوكه من غير ما حد يطلب.
"""

from app.brain.prompts import (
    ANSWER_SHAPE_PROMPT,
    DEFAULT_STYLE,
    STYLE_PROMPTS,
    CONFIDENTIALITY_PROMPT,
    INPUT_ISOLATION_PROMPT,
    NO_SOURCE_LINE_PROMPT,
    VOICE_EXAMPLES_PROMPT,
    SYSTEM_PROMPT,
    build_messages,
    build_system_content,
    style_block,
)


# البرومبت الأساسي بقى = الشخصية + قواعد شكل الجواب (بند الجودة، ١٤ ديسمبر).
BASE_PROMPT = (
    SYSTEM_PROMPT
    + "\n"
    + ANSWER_SHAPE_PROMPT
    + INPUT_ISOLATION_PROMPT
    + CONFIDENTIALITY_PROMPT
    + VOICE_EXAMPLES_PROMPT
    + NO_SOURCE_LINE_PROMPT
)


def test_default_style_leaves_prompt_byte_identical():
    assert build_system_content() == BASE_PROMPT
    assert build_system_content(style=None) == BASE_PROMPT
    assert build_system_content(style="") == BASE_PROMPT
    assert build_system_content(style=DEFAULT_STYLE) == BASE_PROMPT


def test_unknown_style_is_ignored_not_invented():
    assert style_block("whatever") == ""
    assert build_system_content(style="whatever") == BASE_PROMPT


def test_every_style_appends_its_own_line():
    for key in ("brief", "teacher"):
        block = STYLE_PROMPTS[key]
        assert block
        content = build_system_content(style=key)
        assert content.startswith(SYSTEM_PROMPT)
        assert content.endswith(block + "\n")


def test_style_survives_into_the_chat_messages():
    messages = build_messages(inbound_text="اشرح الرابطة", style="brief")
    assert messages[0].role == "system"
    assert STYLE_PROMPTS["brief"] in messages[0].content
    plain = build_messages(inbound_text="اشرح الرابطة")
    assert STYLE_PROMPTS["brief"] not in plain[0].content


def test_style_is_case_and_space_tolerant():
    assert style_block("  BRIEF ") == STYLE_PROMPTS["brief"]
