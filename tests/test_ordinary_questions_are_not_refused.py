"""A joke or a formula is not a claim that needs a citation."""

from app import arithmetic
from app.brain import prompts


def test_spending_a_percentage_of_a_sum_is_computed():
    line = arithmetic.solve("لو معايا 1000 جنيه وصرفت 27% فاضل كام؟")
    assert line is not None
    assert line.startswith("1,000 ناقص 27٪ = ")
    assert "730" in line


def test_the_prompt_says_the_no_source_line_is_for_live_facts_only():
    content = prompts.build_system_content(owner_name="أحمد")
    assert "NO_SOURCE" not in content
    assert "نكتة" in content and "صيغة قانون" in content
    assert "سعر، سعر صرف، خبر" in content
