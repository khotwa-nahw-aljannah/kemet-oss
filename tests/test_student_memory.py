"""Student memory: keyed by a hash, isolated per student, additive only."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import student_memory  # noqa: E402



def test_the_key_never_contains_the_phone_number():
    key = student_memory.student_key("whatsapp", "201000000000")
    assert "201000000000" not in key
    assert len(key) == 32
    # Stable across calls, and different per channel.
    assert key == student_memory.student_key("whatsapp", "201000000000")
    assert key != student_memory.student_key("telegram", "201000000000")


def test_an_unknown_channel_is_refused():
    with pytest.raises(ValueError):
        student_memory.student_key("fax", "123")


async def test_a_new_student_has_no_memory(db_session_factory):
    async with db_session_factory() as session:
        memory = await student_memory.load(session, "whatsapp", "201000000001")
        assert memory["asked_count"] == 0
        assert memory["topics"] == {}
        assert memory["recent"] == []
        assert student_memory.context_line(memory, "الفقه") is None


async def test_a_question_is_remembered_under_its_topic(db_session_factory):
    async with db_session_factory() as session:
        peer = "201000000002"
        await student_memory.record(
            session, "whatsapp", peer, question="إيه حد السرقة؟", topic="الفقه"
        )
        memory = await student_memory.load(session, "whatsapp", peer)
        assert memory["asked_count"] == 1
        assert memory["topics"]["الفقه"] == 1
        assert memory["recent"][0]["q"] == "إيه حد السرقة؟"


async def test_two_students_never_see_each_other(db_session_factory):
    async with db_session_factory() as session:
        await student_memory.record(
            session, "whatsapp", "201000000003", question="إيه حد السرقة؟", topic="الفقه"
        )
        other = await student_memory.load(session, "whatsapp", "201000000004")
        assert other["asked_count"] == 0
        assert other["recent"] == []
        assert other["topics"] == {}


async def test_a_short_request_moves_the_detail_preference(db_session_factory):
    async with db_session_factory() as session:
        peer = "201000000005"
        assert student_memory.detail_request("إيه حد السرقة باختصار؟") == "short"
        assert student_memory.detail_request("وضح أكتر") == "long"
        assert student_memory.detail_request("إيه حد السرقة؟") is None
        await student_memory.record(
            session, "whatsapp", peer, question="إيه حد السرقة باختصار؟", topic="الفقه"
        )
        memory = await student_memory.load(session, "whatsapp", peer)
        assert memory["detail_pref"] == "short"
        assert "مختصر" in student_memory.detail_hint(memory)


async def test_the_context_line_appears_only_after_the_topic_was_seen(db_session_factory):
    async with db_session_factory() as session:
        peer = "201000000006"
        first = await student_memory.record(
            session, "whatsapp", peer, question="إيه حد السرقة؟", topic="الفقه"
        )
        before = {"topics": {}, "recent": [], "detail_pref": "normal", "asked_count": 0}
        assert student_memory.context_line(before, "الفقه") is None
        second = await student_memory.record(
            session, "whatsapp", peer, question="وإيه الدليل؟", topic="الفقه"
        )
        assert student_memory.context_line(first, "الفقه") is not None
        assert second["topics"]["الفقه"] == 2
        assert student_memory.context_line(second, "التفسير") is None


async def test_recent_keeps_the_last_twenty(db_session_factory):
    async with db_session_factory() as session:
        peer = "201000000007"
        for index in range(25):
            await student_memory.record(
                session,
                "whatsapp",
                peer,
                question=f"سؤال رقم {index}",
                topic="الفقه",
            )
        memory = await student_memory.load(session, "whatsapp", peer)
        assert len(memory["recent"]) == student_memory.RECENT_LIMIT
        assert memory["recent"][-1]["q"] == "سؤال رقم 24"
        assert memory["asked_count"] == 25


class _YesClient:
    """Says «نعم» to the one question the banks ask."""

    async def complete(self, messages, temperature=0.0):
        return "نعم"


def _hit():
    from app import banks

    return banks.Hit(
        leaf="fiqh_ruling",
        bank_name="الفقه — السرقة",
        source="كتاب الفقه الشافعي",
        pages="١٠٤",
        question="ما دون ربع الدينار في السرقة",
        options=["لا قطع فيه"],
        correct=0,
        explanation="لخبر مسلم: لا تقطع يد سارق إلا في ربع دينار فصاعدًا.",
        score=1.0,
        computed=False,
    )


async def _fake_answer_hit(question, ask, *, directory=None, search_question=None):
    return _hit()


async def test_the_memory_line_is_the_only_difference(monkeypatch):
    """The item chosen, and the words of the answer, do not depend on memory."""
    from app import banks
    from app.brain.drafting import BrainService

    monkeypatch.setattr(banks, "answer_hit", _fake_answer_hit)
    service = BrainService(None, settings=None, client=_YesClient())
    plain, topic = await service.answer_from_banks_detailed(question="إيه حد السرقة؟")
    assert plain and topic == "الفقه"
    memory = {
        "topics": {"الفقه": 1},
        "recent": [],
        "detail_pref": "normal",
        "asked_count": 1,
    }
    with_memory, topic_again = await service.answer_from_banks_detailed(
        question="وإيه الدليل؟", memory=memory
    )
    assert topic_again == "الفقه"
    assert with_memory.startswith("زي ما قلنا قبل كده في الفقه:")
    assert with_memory.endswith(plain)


async def test_another_topic_gets_no_line(monkeypatch):
    from app import banks
    from app.brain.drafting import BrainService

    monkeypatch.setattr(banks, "answer_hit", _fake_answer_hit)
    service = BrainService(None, settings=None, client=_YesClient())
    memory = {
        "topics": {"التفسير": 3},
        "recent": [],
        "detail_pref": "normal",
        "asked_count": 3,
    }
    reply, _ = await service.answer_from_banks_detailed(
        question="إيه حد السرقة؟", memory=memory
    )
    assert "زي ما قلنا" not in reply


def test_the_topic_reads_like_a_subject():
    assert student_memory.topic_for("المختار من الإقناع — حد السرقة", "fiqh_shafii_l45") == "الفقه"
    assert student_memory.topic_for("المختار من الإقناع", "fiqh_ch1_l1") == "الفقه"
    assert student_memory.topic_for(None, "tafsir_30banks") == "التفسير"
    assert student_memory.topic_for("الوحدة الأولى", "phy_ch2_l3") == "الفيزياء"
    assert student_memory.topic_for("", "unknown_leaf") == "عام"


def _memory_with(question: str) -> dict:
    return {
        "topics": {"الفقه": 1},
        "recent": [{"q": question, "t": "الفقه", "at": "2026-12-11T10:00:00+00:00"}],
        "detail_pref": "normal",
        "asked_count": 1,
    }


def test_a_short_follow_up_is_searched_with_the_question_before_it():
    memory = _memory_with("إيه حد السرقة؟")
    assert student_memory.search_text("وإيه الدليل؟", memory) == (
        "إيه حد السرقة؟ وإيه الدليل؟"
    )
    # A question that carries its own words is searched as typed.
    long_one = "وإيه الدليل على حد السرقة في الفقه؟"
    assert student_memory.search_text(long_one, memory) == long_one
    # No memory, nothing added.
    assert student_memory.search_text("وإيه الدليل؟", None) == "وإيه الدليل؟"


async def test_the_expanded_search_still_verifies_the_typed_question(monkeypatch):
    """The yes/no check reads what the student typed, not the expanded query."""
    from app import banks
    from app.brain.drafting import BrainService

    seen = []

    async def _ask(prompt):
        seen.append(prompt)
        return "نعم"

    async def _hit_for(question, ask, *, directory=None, search_question=None):
        seen.append(f"search:{search_question}")
        return _hit()

    monkeypatch.setattr(banks, "answer_hit", _hit_for)
    service = BrainService(None, settings=None, client=_YesClient())
    memory = _memory_with("إيه حد السرقة؟")
    reply, topic = await service.answer_from_banks_detailed(
        question="وإيه الدليل؟", memory=memory
    )
    assert reply and topic == "الفقه"
    assert seen[0] == "search:إيه حد السرقة؟ وإيه الدليل؟"


async def test_a_miss_is_remembered_for_the_same_student_only(db_session_factory):
    async with db_session_factory() as session:
        await student_memory.record_miss(
            session, "whatsapp", "201000000010", question="إيه حكم صلاة الجماعة؟"
        )
        await student_memory.record_miss(
            session, "whatsapp", "201000000010", question="إيه حكم صلاة الجماعة؟"
        )
        memory = await student_memory.load(session, "whatsapp", "201000000010")
        assert student_memory.asked_before_without_an_answer(
            memory, "إيه حكم صلاة الجماعة؟"
        ) == 2
        assert student_memory.asked_before_without_an_answer(
            memory, "إيه حد السرقة؟"
        ) == 0
        other = await student_memory.load(session, "whatsapp", "201000000011")
        assert other["misses"] == {}
