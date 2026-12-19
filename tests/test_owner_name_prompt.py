"""The owner's name is known from his file, so the model may not deny it."""

from app.brain import prompts


def test_the_name_and_the_no_denial_rule_are_in_the_prompt():
    content = prompts.build_system_content(owner_name="أحمد")
    assert "صاحبك اسمه أحمد" in content
    assert "متقولش إنك مش عارف اسمه" in content


def test_no_name_means_no_claim():
    content = prompts.build_system_content(owner_name=None)
    assert "صاحبك اسمه" not in content


def test_the_reply_is_written_to_him_not_as_him():
    content = prompts.build_system_content(owner_name="أحمد")
    assert "اسمك أحمد" in content
    assert "متقولش «اسمي أحمد»" in content
    assert "حد تالت" in content
