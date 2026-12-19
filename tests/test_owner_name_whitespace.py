"""A display name of spaces is not a name the prompt may claim."""

from app.brain import prompts


def test_a_whitespace_name_is_not_a_name():
    content = prompts.build_system_content(owner_name="   ")
    assert "صاحبك اسمه" not in content
    assert "اسمك" not in content
