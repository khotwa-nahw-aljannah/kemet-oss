"""من الرسالة للملف: هل الطلب تصميم؟ وهل الملف طالع فعلًا؟"""
from __future__ import annotations

import os
from datetime import datetime, timezone

import pytest

from kemet_ext import design, design_intent
from kemet_ext.assistant import handle as assistant_handle
from kemet_ext.tasks import TaskStore

NOW = datetime(2026, 12, 13, 10, 0, tzinfo=timezone.utc)


def test_design_requests_are_recognised():
    for text in ("اعمل لي بوستر لمطعمي", "صمم لي ستوري", "محتاج ثمبنيل",
                 "اعمل لي تصميم لدرس النحو", "design me a banner"):
        assert design_intent.is_design_request(text) is True, text


def test_questions_about_design_are_left_to_the_model():
    assert design_intent.is_design_request("إزاي أعمل تصميم حلو؟") is False
    assert design_intent.is_design_request("يعني إيه ثمبنيل") is False


def test_ordinary_messages_are_not_design():
    assert design_intent.is_design_request("فكرني أذاكر الفيزياء بكرة") is False
    assert design_intent.is_design_request("") is False


def test_handle_produces_a_file_with_a_matching_caption():
    result = design_intent.handle("اعمل لي ستوري خصم 50% | آخر يوم الجمعة")
    assert result.ok is True
    assert result.mime in ("image/png", "image/svg+xml")
    assert result.data
    assert "ستوري" in result.caption
    assert "خصم ٥٠٪" in result.caption


def test_handle_names_the_file_after_the_size():
    result = design_intent.handle("اعمل لي بوستر لمطعمي | افتتاح")
    assert result.filename.startswith("poster-")
    assert result.filename.endswith(".png") or result.filename.endswith(".svg")


def test_handle_says_when_the_file_is_svg(monkeypatch):
    monkeypatch.setattr(design, "render", lambda spec, max_width=1080: (b"<svg/>", "image/svg+xml"))
    result = design_intent.handle("اعمل لي بوستر")
    assert "SVG" in result.caption
    assert result.filename.endswith(".svg")


def test_handle_writes_the_file_when_a_folder_is_given(tmp_path):
    result = design_intent.handle("اعمل لي بوستر لمطعمي | افتتاح", out_dir=str(tmp_path))
    assert result.path and os.path.exists(result.path)
    with open(result.path, "rb") as fh:
        assert fh.read() == result.data


def test_handle_refuses_a_request_with_nothing_to_design():
    """«اعمل لي تصميم» لوحدها مش طلب: بنسأل بدل ما نطلع بوستر فاضي."""
    result = design_intent.handle("اعمل لي تصميم")
    assert result.ok is False
    assert result.data == b""
    assert "عن إيه" in result.caption


def test_handle_returns_not_ok_for_a_non_design_message():
    result = design_intent.handle("فكرني أذاكر")
    assert result.ok is False and result.caption == ""


def test_the_assistant_answers_a_design_request_with_a_caption():
    answer = assistant_handle("اعمل لي بوستر لمطعمي | افتتاح فرع دمياط", TaskStore(), now=NOW)
    assert "جاهز" in answer and "بوستر" in answer


def test_a_design_request_does_not_create_a_task():
    store = TaskStore()
    assistant_handle("اعمل لي ستوري خصم 50% | آخر يوم", store, now=NOW)
    assert store.list() == []


def test_tasks_still_work_after_the_design_branch():
    store = TaskStore()
    answer = assistant_handle("فكرني أذاكر الفيزياء بكرة", store, now=NOW)
    assert "الفيزياء" in answer and len(store.list()) == 1


def test_design_caption_has_no_double_separators():
    result = design_intent.handle("اعمل لي بوستر | افتتاح")
    assert "——" not in result.caption and "  " not in result.caption
