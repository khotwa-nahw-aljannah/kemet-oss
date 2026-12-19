"""تصنيف الطلب: الواضح بيمشي بسرعة، والغامض بيروح للموديل."""
from __future__ import annotations

import pytest

from kemet_ext import classify as cl


def test_a_reminder_is_routed_to_tasks():
    out = cl.route("فكرني أذاكر الفيزياء بكرة")
    assert out["capability"] == "tasks"
    assert out["needs_model"] is False


def test_a_design_request_is_routed_to_design():
    assert cl.route("اعمل لي بوستر لمطعمي")["capability"] == "design"


def test_a_code_question_is_routed_to_the_tutor():
    assert cl.route("الكود بتاعي فيه خطأ في دالة بايثون")["capability"] == "tutor"


def test_a_search_request_is_routed_to_live_web():
    assert cl.route("ابحث لي عن سعر الجهاز ده")["capability"] == "live_web"


def test_a_voice_note_is_routed_to_voice():
    assert cl.route("عندي رسالة صوتية عايز تحوّلها")["capability"] == "voice"


def test_an_unclear_message_goes_to_the_model():
    out = cl.route("يعني إيه ده")
    assert out["needs_model"] is True
    assert out["capability"] == "chat"


def test_an_empty_message_needs_the_model():
    assert cl.classify("")["needs_model"] if False else cl.classify("").needs_model is True


def test_confidence_rises_with_more_hits():
    one = cl.classify("فكرني").confidence
    many = cl.classify("فكرني ذكرني افتكرني بكرة").confidence
    assert many >= one


def test_explain_says_where_it_goes():
    assert "رايح للموديل" in cl.explain("حاجة غامضة")
    assert "اتصنّف" in cl.explain("اعمل لي تصميم")


def test_every_rule_maps_to_a_known_capability():
    for name in cl.RULES:
        assert cl.CAPABILITY[name]
