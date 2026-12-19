"""عائلة التشابه: ٧١ حالة في الاتجاهين، تتشغّل مع كل تغيير في الدالة.

الاتنين اللي بيتقاسوا مع بعض: اللي لازم يعدّي (نفس الإجابة بصيغة تانية) واللي
لازم يتفرّق (إشارة معكوسة، وحدة متبدلة، رقم مختلف). الغلطة اللي العائلة دي
موجودة عشانها: تصليح حالة كان بيكسر حالة تانية.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent / "fixtures"))

from families_similarity import DIFFERENT, SAME  # noqa: E402

from app.tool_executor import _text_similarity  # noqa: E402

PASS_AT = 0.9
SEPARATE_AT = 0.4


def _similarity(first: str, second: str) -> float:
    result = asyncio.run(_text_similarity({"first": first, "second": second}))
    return float(result["similarity"])


def test_the_same_answer_written_differently_passes():
    failures = [(a, b, _similarity(a, b)) for a, b in SAME
                if _similarity(a, b) < PASS_AT]
    assert failures == []


def test_a_different_answer_stays_separate():
    failures = [(a, b, _similarity(a, b)) for a, b in DIFFERENT
                if _similarity(a, b) > SEPARATE_AT]
    assert failures == []
