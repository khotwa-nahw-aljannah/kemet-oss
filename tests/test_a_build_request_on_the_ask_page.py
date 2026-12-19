"""«اسأل كيميت» لازم تبني التطبيق، مش تقول «مفيش مصدر موثوق».

١٩ ديسمبر ٢٠٢٦ — طلب الوالد: مفيش سطح شات يقول «مفيش مصدر» على طلب تطبيق.
المسار ده (`/api/chat/stream`، صفحة `web/ask.js`) كان لسه من غير الباني،
والشات الأساسي وتليجرام بقوا فيه.
"""

import inspect

from app import api


def test_the_ask_page_calls_the_builder():
    source = inspect.getsource(api.chat_stream)
    assert "_app_build_answer_for_stream(" in source


def test_the_build_runs_before_any_model_or_search_answer():
    source = inspect.getsource(api.chat_stream)
    build_at = source.index("_app_build_answer_for_stream(session")
    assert build_at < source.index("search_answers.in_app(")
    assert build_at < source.index("tool_intent.handle(")


def test_the_helper_checks_the_same_build_request_words():
    source = inspect.getsource(api._app_build_answer_for_stream)
    assert "looks_like_build_request(" in source


def test_the_helper_uses_the_builder_and_stores_the_file():
    source = inspect.getsource(api._app_build_answer_for_stream)
    assert "app_builder.build(" in source
    assert "MediaStore(" in source
    assert "media_id" in source
