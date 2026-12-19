"""Phase 3: reply length follows the detail this student asked for.

The bank answer is composed in code, not written by the model, so the
student's "short" preference has to shorten the reply here. The answer line
itself never changes: only the explanation around it goes.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import banks, student_memory  # noqa: E402
from app.banks import Hit  # noqa: E402


class _YesClient:
    async def complete(self, messages, temperature=0.0):
        return "نعم"


def _hit(computed: bool = False) -> Hit:
    return Hit(
        leaf="fiqh_ruling",
        bank_name="الفقه — السرقة",
        source="كتاب الفقه الشافعي",
        pages="١٠٤",
        question="ما دون ربع الدينار في السرقة",
        options=["لا قطع فيه"],
        correct=0,
        explanation="لخبر مسلم: لا تقطع يد سارق إلا في ربع دينار فصاعدًا.",
        score=1.0,
        computed=computed,
    )


def _memory(pref: str, topics: dict | None = None) -> dict:
    return {
        "topics": topics or {},
        "recent": [],
        "detail_pref": pref,
        "asked_count": 1,
    }


async def _fake_answer_hit(question, ask, *, directory=None, search_question=None):
    return _hit()


async def test_short_preference_drops_the_explanation(monkeypatch):
    from app.brain.drafting import BrainService

    monkeypatch.setattr(banks, "answer_hit", _fake_answer_hit)
    service = BrainService(None, settings=None, client=_YesClient())
    reply, topic = await service.answer_from_banks_detailed(
        question="إيه حد السرقة؟", memory=_memory("short")
    )
    assert topic == "الفقه"
    assert "لا قطع فيه" in reply
    assert "كتاب الفقه الشافعي" in reply
    assert "لخبر مسلم" not in reply


async def test_normal_preference_keeps_the_explanation(monkeypatch):
    from app.brain.drafting import BrainService

    monkeypatch.setattr(banks, "answer_hit", _fake_answer_hit)
    service = BrainService(None, settings=None, client=_YesClient())
    reply, _ = await service.answer_from_banks_detailed(
        question="إيه حد السرقة؟", memory=_memory("normal")
    )
    assert "لخبر مسلم" in reply


async def test_asking_for_short_in_the_same_message_shortens_it(monkeypatch):
    from app.brain.drafting import BrainService

    monkeypatch.setattr(banks, "answer_hit", _fake_answer_hit)
    service = BrainService(None, settings=None, client=_YesClient())
    reply, _ = await service.answer_from_banks_detailed(
        question="إيه حد السرقة؟ باختصار", memory=_memory("normal")
    )
    assert "لخبر مسلم" not in reply
    assert "لا قطع فيه" in reply


async def test_a_short_computed_reply_still_says_computed(monkeypatch):
    from app.brain.drafting import BrainService

    async def _computed(question, ask, *, directory=None, search_question=None):
        return _hit(computed=True)

    monkeypatch.setattr(banks, "answer_hit", _computed)
    service = BrainService(None, settings=None, client=_YesClient())
    reply, _ = await service.answer_from_banks_detailed(
        question="إيه حد السرقة؟", memory=_memory("short")
    )
    assert "محسوبة" in reply


def test_a_short_reply_never_loses_the_answer_line():
    hit = _hit()
    short = banks.compose_short(hit)
    assert short.splitlines()[0].strip() == hit.answer_text
    assert len(short) < len(banks.compose(hit))


async def test_a_long_preference_does_not_change_the_reply(monkeypatch):
    from app.brain.drafting import BrainService

    monkeypatch.setattr(banks, "answer_hit", _fake_answer_hit)
    service = BrainService(None, settings=None, client=_YesClient())
    reply, _ = await service.answer_from_banks_detailed(
        question="إيه حد السرقة؟", memory=_memory("long")
    )
    assert reply == banks.compose(_hit())


def test_effective_detail_reads_the_message_first():
    assert student_memory.effective_detail(_memory("normal"), "وضح أكتر") == "long"
    assert student_memory.effective_detail(_memory("short"), "إيه حد السرقة؟") == "short"
    assert student_memory.effective_detail(None, "إيه حد السرقة؟") == "normal"
