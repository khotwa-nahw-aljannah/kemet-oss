"""A hanging provider cannot eat the chain's budget, and the campaign never touches horde.

١٨ ديسمبر ٢٠٢٦: مزوّد واحد بيسحب كان بياخد ١٢ ثانية من ٤٥ في كل سؤال،
والتلاتة اللي بعده بيتسابوا من غير فرصة. وكذلك: الحملة ممنوعة على horde —
هو المزوّد الوحيد اللي كان بيرد فعلًا وسقفه المرفوع لرسايل أحمد الحقيقية.
"""

import inspect
from types import SimpleNamespace

from app.brain import drafting


def test_one_provider_does_not_get_half_the_budget_when_four_are_left():
    assert round(drafting._provider_timeout(45, 4), 2) == 11.25
    assert drafting._provider_timeout(45, 4) < 12.0


def test_a_single_provider_left_still_gets_the_full_ceiling():
    assert drafting._provider_timeout(45, 1) == 12.0


def test_the_share_never_drops_below_five_seconds():
    assert drafting._provider_timeout(6, 4) == 5.0
    assert drafting._provider_timeout(0.5, 3) == 5.0


def test_the_campaign_never_gets_horde():
    chain = [SimpleNamespace(key="kilo"), SimpleNamespace(key="horde")]
    assert [e.key for e in drafting._chain_for_account(chain, True)] == ["kilo"]


def test_a_real_message_keeps_horde():
    chain = [SimpleNamespace(key="kilo"), SimpleNamespace(key="horde")]
    assert [e.key for e in drafting._chain_for_account(chain, False)] == ["kilo", "horde"]


def test_the_loop_uses_the_share_and_not_half_the_budget():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "remaining / 2" not in source
    assert "_provider_timeout(" in source
    assert "_chain_for_account(chain, PROBE_ACCOUNT.get())" in source


def test_a_code_turn_can_wait_longer_than_the_twelve_second_ceiling():
    """ملف تطبيق كامل محتاج وقت؛ ١٢ ثانية بتقطع الموديل في نص الكود."""
    assert drafting._provider_timeout(150, 4, ceiling=45.0) == 37.5
    assert drafting._provider_timeout(150, 1, ceiling=45.0) == 45.0
    # الافتراضي ماتغيّرش: تيرن عادي لسه ١٢ ثانية كحد أقصى.
    assert drafting._provider_timeout(600, 1) == 12.0
