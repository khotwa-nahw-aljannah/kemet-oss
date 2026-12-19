import pytest

from kemet_ext.context_budget import ContextBuilder


def test_the_current_turn_is_always_kept():
    b = ContextBuilder(ceiling=5)
    b.add("dialogue", "قديم جدا " * 20)
    out = b.build(current_turn="سؤالي")
    assert "سؤالي" in out["text"]


def test_sections_come_in_priority_order():
    b = ContextBuilder(ceiling=100)
    b.add("tools", "أداة")
    b.add("guidance", "توجيه")
    out = b.build(current_turn="سؤال")
    assert out["text"].index("توجيه") < out["text"].index("أداة")


def test_oldest_dialogue_is_dropped_first():
    b = ContextBuilder(ceiling=8)
    b.add("dialogue", "رسالة قديمة")
    b.add("dialogue", "رسالة جديدة")
    out = b.build(current_turn="سؤال")
    assert "رسالة جديدة" in out["text"]
    assert "رسالة قديمة" not in out["text"]


def test_dropped_sections_are_reported():
    b = ContextBuilder(ceiling=3)
    b.add("tools", "تعريفات أدوات طويلة")
    out = b.build(current_turn="سؤال")
    assert "tools" in out["dropped"]


def test_an_unknown_section_is_refused():
    with pytest.raises(ValueError):
        ContextBuilder(ceiling=10).add("random", "x")


def test_an_empty_turn_is_refused():
    with pytest.raises(ValueError):
        ContextBuilder(ceiling=10).build(current_turn="   ")


def test_a_turn_larger_than_the_ceiling_is_truncated_not_dropped():
    b = ContextBuilder(ceiling=2)
    out = b.build(current_turn="كلمة كلمة كلمة كلمة")
    assert out["truncated"] is True
    assert "كلمة" in out["text"]


def test_guidance_survives_a_very_long_turn():
    b = ContextBuilder(ceiling=20)
    b.add("guidance", "متقولش حاجة من غير مصدر")
    out = b.build(current_turn="سؤال طويل " * 50)
    assert "متقولش حاجة من غير مصدر" in out["text"]
    assert out["truncated"] is True


def test_lower_sections_are_not_added_after_a_higher_one_drops():
    b = ContextBuilder(ceiling=12)
    b.add("memory", "ذاكرة طويلة جدا " * 5)
    b.add("tools", "أداة")
    out = b.build(current_turn="سؤال")
    assert "أداة" not in out["text"]
