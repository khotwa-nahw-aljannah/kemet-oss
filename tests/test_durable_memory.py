"""ذاكرة دائمة: مفيش نسيان صامت، والقديم لسه بيتسترجع."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from kemet_ext import durable_memory as dm


def test_a_turn_is_stored_on_both_sides():
    memory = dm.DurableMemory()
    memory.add_turn("إيه إعراب العلم نور؟", "مبتدأ مرفوع")
    assert memory.count("message") == 2
    assert memory.records[0].role == "user"


def test_an_old_conversation_is_still_found_after_many_others():
    memory = dm.DurableMemory()
    memory.add_turn("سؤال قديم عن الطاقة الشمسية", "إجابة قديمة عن الطاقة")
    for i in range(2000):
        memory.add_turn(f"سؤال رقم {i} عن حاجة تانية", f"رد رقم {i}")
    found = memory.search("الطاقة الشمسية")
    assert found, "القديم اختفى من الاسترجاع"
    assert "الطاقة الشمسية" in found[0].text


def test_nothing_is_pruned_automatically():
    memory = dm.DurableMemory()
    for i in range(50):
        memory.add("message", f"رسالة {i}", at="2020-01-01T00:00:00+00:00")
    assert memory.count() == 50
    assert not hasattr(memory, "prune")


def test_a_rollup_summarises_without_deleting():
    memory = dm.DurableMemory()
    old = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
    for i in range(3):
        memory.add("message", f"قديم {i}", at=old)
    summary = memory.rollup(days=30)
    assert summary is not None and summary.kind == "summary"
    assert memory.count("message") == 3


def test_deleting_needs_an_explicit_user_order():
    memory = dm.DurableMemory()
    record = memory.add("note", "ملاحظة")
    with pytest.raises(PermissionError):
        memory.delete(record.id, by_user=False)
    assert memory.delete(record.id, by_user=True) is True
    assert memory.count() == 0


def test_an_unknown_kind_is_refused():
    with pytest.raises(ValueError):
        dm.DurableMemory().add("guess", "نص")


def test_empty_text_is_refused():
    with pytest.raises(ValueError):
        dm.DurableMemory().add("message", "   ")


def test_decisions_are_stored_as_their_own_kind():
    memory = dm.DurableMemory()
    memory.add("decision", "قررنا نستخدم تصميم محلي بدل كانفا")
    assert memory.count("decision") == 1


def test_search_returns_nothing_for_an_empty_query():
    memory = dm.DurableMemory()
    memory.add("message", "أي حاجة")
    assert memory.search("  ") == []


def test_the_statement_is_explicit():
    text = dm.statement()
    assert "مفيش تقليم تلقائي" in text
    assert "بأمر صريح" in text
