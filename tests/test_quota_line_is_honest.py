"""The quota sentence is decided by the real quota, not by a «429» in an error.

١٨ ديسمبر ٢٠٢٦: كل سؤال في شات التطبيق كان بيرجع «خلصت الحصة اليومية»
والسلسلة فيها مزوّد شغال، لأن القرار كان بيدوّر على «429» جوه نص الخطأ.
مزوّد واحد بيرد 429 (جيميناي) كان بيخلّي الرد كله «الحصة خلصت» حتى لو
الباقي فشل لسبب تاني خالص: kilo خلّص العرض المجاني، وpollinations بيسحب
من غير رد.
"""

import inspect

import pytest

from app import model_registry, provider_quota
from app.brain import drafting


class _Service:
    """خدمة وهمية: الفحص محتاج جلسة بس."""

    session = object()


@pytest.mark.parametrize("left,expected", [([], True), (["kilo"], False),
                                           (["kilo", "horde"], False)])
async def test_quota_is_gone_only_when_no_provider_is_left(monkeypatch, left, expected):
    async def fake_filter(session, chain, cap=None):
        return list(left)

    monkeypatch.setattr(provider_quota, "filter_chain", fake_filter)
    monkeypatch.setattr(model_registry, "usable", lambda: ["kilo", "horde"])
    assert await drafting.BrainService._quota_is_gone(_Service()) is expected


async def test_a_broken_check_never_claims_the_quota_is_gone(monkeypatch):
    async def boom(session, chain, cap=None):
        raise RuntimeError("دفتر الحصص وقع")

    monkeypatch.setattr(provider_quota, "filter_chain", boom)
    assert await drafting.BrainService._quota_is_gone(_Service()) is False


def test_the_turn_does_not_decide_the_quota_line_from_error_text():
    source = inspect.getsource(drafting.BrainService._answer_in_app_turn)
    assert "await self._quota_is_gone()" in source
    for marker in ('"429"', "requests per day", "RPD"):
        assert marker not in source, marker
