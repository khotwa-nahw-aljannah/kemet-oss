"""«فرّحني» gets something that cheers him, not advice.

١٩ ديسمبر ٢٠٢٦: «قولي حاجة تفرحني» في شات التطبيق ردّ عليه «وفرحني إنك بتفكر
في حاجة تفرحك بدل ما تقعد تسحب» — نصيحة، مش حاجة تفرّح.
"""

from app.brain import prompts


def test_the_prompt_asks_for_something_real_when_he_wants_cheering():
    content = prompts.build_system_content()
    assert "ادّيله حاجة فعلية" in content
    assert "نكتة قصيرة" in content


def test_the_rule_sits_with_the_voice_rules():
    assert "فرّحني" in prompts.SYSTEM_PROMPT


def test_the_rule_forbids_inventing_a_story_about_himself():
    """الرد الأول اخترع حكاية عن نفسه («لقيت قطعة كرتون في الدرج»)."""
    assert "ماتخترعش حكاية عن نفسك" in prompts.SYSTEM_PROMPT
