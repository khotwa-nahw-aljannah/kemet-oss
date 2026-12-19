"""فصل سياسات البرومبت: التقسيم بيرجّع نفس النص، والتعديل بيمس قسم واحد بس."""

import pytest

from app.brain import policy_sections, prompts


def test_composing_the_sections_returns_the_prompt_byte_for_byte():
    parts = policy_sections.sections(prompts.SYSTEM_PROMPT)

    assert policy_sections.compose(parts) == prompts.SYSTEM_PROMPT


def test_the_sections_have_the_expected_names_in_order():
    names = [name for name, _ in policy_sections.sections(prompts.SYSTEM_PROMPT)]

    assert names == list(policy_sections.NAMES)


def test_every_section_has_text():
    for name, body in policy_sections.sections(prompts.SYSTEM_PROMPT):
        assert body.strip(), name


def test_editing_one_section_leaves_the_others_identical():
    before = policy_sections.sections(prompts.SYSTEM_PROMPT)

    edited = policy_sections.replace("voice", "كلامك:\n- سطر واحد بس.\n", prompts.SYSTEM_PROMPT)
    after = dict(policy_sections.sections(edited))

    for name, body in before:
        if name == "voice":
            assert after[name] == "كلامك:\n- سطر واحد بس.\n"
        else:
            assert after[name] == body


def test_an_unknown_section_is_refused():
    with pytest.raises(KeyError):
        policy_sections.replace("nope", "x", prompts.SYSTEM_PROMPT)


def test_a_missing_marker_is_reported():
    with pytest.raises(ValueError):
        policy_sections.sections("نص مالوش أي قسم معروف")


def test_versions_only_change_for_the_edited_section():
    edited = policy_sections.replace("limits", "متقولش أبدًا إنك ذكاء صناعي.\n", prompts.SYSTEM_PROMPT)

    assert policy_sections.changed(prompts.SYSTEM_PROMPT, edited) == ["limits"]


def test_every_section_has_a_version():
    marks = policy_sections.versions(prompts.SYSTEM_PROMPT)

    assert set(marks) == set(policy_sections.NAMES)
    assert all(len(value) == 8 for value in marks.values())


def test_the_religious_rule_lives_in_the_thinking_section_only():
    body = dict(policy_sections.sections(prompts.SYSTEM_PROMPT))["thinking"]

    assert "دار الإفتاء" in body
    assert all("دار الإفتاء" not in text
               for name, text in policy_sections.sections(prompts.SYSTEM_PROMPT) if name != "thinking")


def test_the_answer_shape_prompt_is_a_separate_block():
    assert prompts.ANSWER_SHAPE_PROMPT.startswith("شكل الجواب:")
    assert "شكل الجواب:" not in prompts.SYSTEM_PROMPT
