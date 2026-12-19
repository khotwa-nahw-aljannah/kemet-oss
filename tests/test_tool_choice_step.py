"""خطوة اختيار الأداة قبل التنفيذ (فكرة gpt-researcher، Apache-2.0).

الخطوة دي بتختار بس: مابتشغّلش أي أداة، وبتشتغل في الخلفية على عينة من
التيرنات عشان تتقاس من غير ما تزوّد زمن أي رد (١٩ ديسمبر ٢٠٢٦).
"""

import asyncio
import inspect

from app.brain import drafting, tool_choice


class _Tool:
    def __init__(self, name, description):
        self.name = name
        self.description = description


TOOLS = [_Tool("time.now", "الوقت الحالي"), _Tool("web.search", "بحث ويب")]


class _Client:
    def __init__(self, answer):
        self.answer = answer
        self.calls = 0

    async def complete(self, messages):
        self.calls += 1
        return self.answer


def test_a_tool_name_with_a_dot_is_matched_exactly():
    # اسم الأداة نفسه فيه نقطة، فالتقسيم على النقطة كان بيخلي المطابقة تفشل
    names = {t.name for t in TOOLS}
    assert tool_choice.parse_choice("web.search", names) == "web.search"
    assert tool_choice.parse_choice("web.search.", names) == "web.search"
    assert tool_choice.parse_choice("time.now", names) == "time.now"


def test_none_means_the_model_needs_no_tool():
    names = {t.name for t in TOOLS}
    assert tool_choice.parse_choice("NONE", names) is None
    assert tool_choice.parse_choice("", names) is None
    assert tool_choice.parse_choice("مش محتاج أداة", names) is None


def test_the_step_only_chooses_and_never_executes():
    # القرار لوحده: مفيش تنفيذ ولا استدعاء لأي أداة من هنا
    source = inspect.getsource(tool_choice)
    assert "tool_executor" not in source
    assert ".run(" not in source


def test_a_failed_choice_changes_nothing():
    class _Broken:
        async def complete(self, messages):
            raise RuntimeError("provider down")

    assert asyncio.run(tool_choice.choose(_Broken(), "الساعة كام", TOOLS)) is None


def test_sampling_is_deterministic_and_cheap():
    # نفس السؤال بيدّي نفس القرار، والعينة مش كل تيرن
    assert tool_choice.sampled("الساعة كام") == tool_choice.sampled("الساعة كام")
    hits = sum(1 for i in range(200) if tool_choice.sampled(f"سؤال {i}"))
    assert 0 < hits < 200


def test_the_turn_runs_the_choice_in_the_background():
    # التوصيل: بيتبعت كـtask في الخلفية، ومحاط بحاجز
    source = inspect.getsource(drafting.BrainService.draft_for_inbound)
    assert "tool_choice.sampled(" in source
    assert "asyncio.create_task(" in source
    assert "_shadow_tool_choice(" in source
