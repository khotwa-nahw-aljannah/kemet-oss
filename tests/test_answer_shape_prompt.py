"""أربع قواعد شكل الجواب (كانت في قايمة الانتظار) بقت في البرومبت فعلاً.

القواعد: تفكيك السؤال متعدد المطلوب بترتيب السؤال، مراجعة الحساب قبل التسليم،
سؤال ناقص = سطر توضيحي + أقرب تفسير، والأرقام في سطر والنتيجة في آخر سطر.
"""

from app.brain import prompts


def test_the_four_rules_are_in_the_system_prompt():
    content = prompts.build_system_content()

    assert "أكتر من مطلوب" in content
    assert "راجع الحساب" in content
    assert "سطر توضيحي واحد" in content
    assert "النتيجة في آخر سطر" in content


def test_the_rules_come_after_the_personality_and_before_the_style():
    content = prompts.build_system_content(style="teacher")

    assert content.startswith(prompts.SYSTEM_PROMPT)
    assert content.index(prompts.ANSWER_SHAPE_PROMPT) > content.index("انت كيميت")
    assert content.index("معلّم خطوة بخطوة") > content.index(prompts.ANSWER_SHAPE_PROMPT)


def test_the_rules_appear_once_even_with_memories_and_state():
    content = prompts.build_system_content(
        owner_name="أحمد",
        memories=[{"content": "بيدرس كيميا"}],
        state_block="متوتر شوية",
        style="brief",
    )

    assert content.count(prompts.ANSWER_SHAPE_PROMPT) == 1


def test_the_shape_rules_do_not_break_the_no_markdown_rule():
    """الشكل الجديد سطور عادية، مش قوايم ماركداون — تيليجرام."""
    assert "**" not in prompts.ANSWER_SHAPE_PROMPT
    assert "- " not in prompts.ANSWER_SHAPE_PROMPT
    assert "1." not in prompts.ANSWER_SHAPE_PROMPT


def test_the_message_carries_the_shape_rules_to_the_model():
    messages = prompts.build_messages(inbound_text="اشرح الرابطة التساهمية")

    assert messages[0].role == "system"
    assert "النتيجة في آخر سطر" in messages[0].content
