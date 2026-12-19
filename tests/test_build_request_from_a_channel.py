"""طلب تطبيق من قناة (تليجرام/واتساب) لازم يوصل للباني، مش لسطر «مفيش مصدر».

١٩ ديسمبر ٢٠٢٦: الباني اتأكد لايف في محادثة التطبيق (كوميت 1b8d630)، لكن طلب
«اعملي تطبيق آلة حاسبة» على مسار القنوات رجع «مفيش مصدر موثوق للسؤال ده».
السبب في الكود: `_app_build_answer_in_app` متنادي من `_answer_in_app_turn` بس،
و`draft_for_inbound` (اللي تليجرام والواتساب بيمشوا عليه) مابيشوفش الباني خالص.
وقرار الوالد إن الملف يوصل لأحمد على تليجرام — فده مسار لازم يبني.
"""

import inspect

from app.brain import drafting


def test_a_build_request_from_a_channel_reaches_the_builder():
    source = inspect.getsource(drafting.BrainService.draft_for_inbound)
    assert "_app_build_for_channel(" in source


def test_the_build_runs_before_the_channel_answer_is_drafted():
    source = inspect.getsource(drafting.BrainService.draft_for_inbound)
    assert source.index("_app_build_for_channel(") < source.index("await self._ask(")


def test_the_channel_builder_checks_the_same_build_request_words():
    source = inspect.getsource(drafting.BrainService._app_build_for_channel)
    assert "looks_like_build_request(" in source


def test_the_channel_builder_uses_the_builder_and_queues_the_file():
    source = inspect.getsource(drafting.BrainService._app_build_for_channel)
    assert "app_builder.build(" in source
    assert "enqueue_built_app(" in source


def test_the_channel_builder_answers_on_the_channel_it_came_from():
    source = inspect.getsource(drafting.BrainService._app_build_for_channel)
    assert "provider=provider" in source
    assert "recipient_id=recipient_id" in source
