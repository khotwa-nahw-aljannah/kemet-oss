"""عدّادات اختيار الأداة في وضع الظل — مقاسة مش محسوبة في اللوج."""

import inspect

from app import main
from app.brain import tool_choice


def test_the_endpoint_reports_counts_and_no_question_text():
    # العدّادات بس: ولا مفتاح سؤال ولا صاحب حساب
    source = inspect.getsource(main.health_tool_choice)
    assert "model_only" in source
    assert "recent" in source
    assert "question_key" not in source
    assert "owner_id" not in source


def test_the_recorder_stores_a_key_not_the_question():
    # السؤال نفسه مايتخزنش، مفتاحه بس
    source = inspect.getsource(tool_choice.record)
    assert "sha256" in source
    assert "question_key" in source


def test_the_app_chat_path_measures_too():
    # المسار التاني (شات التطبيق) كان بره القياس زي أول مرة
    from app import api

    source = inspect.getsource(api)
    assert "_shadow_tool_choice_bg(" in source
    assert "tool_choice.sampled(" in source
