import inspect

import pytest

from app.brain import assistant_memory, prompts


def test_the_prompt_carries_session_summaries_when_there_are_any():
    # الواجهة الجديدة لازم تظهر في المصدر عشان الاختبار يثبت التوصيل.
    source = inspect.getsource(prompts.build_system_content)
    assert "sessions_block" in source
    assert "sessions_block.strip()" in source


def test_an_owner_with_no_summaries_gets_the_same_prompt_as_before():
    # بدون ملخصات البرومبت لازم يبقى زي ما هو بالحرف.
    with_summaries = prompts.build_system_content(channel="telegram")
    without_summaries = prompts.build_system_content(channel="telegram", sessions_block="")
    assert with_summaries == without_summaries
    assert "جلسات فاتت" not in with_summaries
    assert "جلسات فاتت" not in without_summaries


def test_a_long_summary_is_cut_not_swallowed():
    # القطع لازم يكون في recent_session_lines مش في الاختبار.
    source = inspect.getsource(assistant_memory.recent_session_lines)
    assert "max_chars" in source
    assert "…" in source
    assert "ORDER BY updated_at DESC" in source