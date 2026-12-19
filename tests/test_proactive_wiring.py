"""المبادرة مفتوحة، ومحترمة: بتقترح بس، ومستحيل تنفذ من غير موافقة."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from kemet_ext import assemble, proactive

NOW = datetime(2026, 12, 13, 15, 0)          # ٣ العصر — مش ساعات هدوء


def _due(text="مراجعة النحو", key="task:1"):
    return proactive.Candidate("task_due", text, due_at=NOW - timedelta(hours=1), key=key)


def _rt(**kw):
    return assemble.build({proactive.FLAG: "1"}, open_bot=True, **kw)


def _ask(rt, **kw):
    base = dict(candidates=(_due(),),
                last_user_message_at=NOW - timedelta(minutes=300))
    base.update(kw)
    return rt.suggest(NOW, **base)


def test_off_by_default():
    rt = assemble.build({}, open_bot=True)
    assert rt.proactive_on is False
    assert rt.suggest(NOW, candidates=(_due(),)).send is False


def test_switched_on_by_the_env_flag():
    assert _rt().proactive_on is True


def test_the_code_cannot_open_the_gate_without_the_env():
    rt = assemble.build({}, open_bot=True, proactive_flag=True)
    assert rt.proactive_on is False          # البيئة هي اللي بتفتح
    assert any("مبادرة" in item for item in rt.missing)


def test_the_code_can_close_the_gate():
    rt = assemble.build({proactive.FLAG: "1"}, open_bot=True, proactive_flag=False)
    assert rt.proactive_on is False


def test_quiet_hours_are_respected():
    late = datetime(2026, 12, 13, 23, 30)
    out = _rt().suggest(late, candidates=(_due(),),
                        last_user_message_at=late - timedelta(minutes=300))
    assert out.send is False and out.reason == "ساعات هدوء"


def test_a_user_who_just_spoke_is_not_interrupted():
    out = _ask(_rt(), last_user_message_at=NOW - timedelta(minutes=10))
    assert out.send is False and "المستخدم" in out.reason


def test_one_suggestion_a_day_at_most():
    out = _ask(_rt(), sent_today=1)
    assert out.send is False and "سقف" in out.reason


def test_a_due_task_produces_one_short_suggestion():
    out = _ask(_rt())
    assert out.send is True
    assert out.text and "مراجعة النحو" in out.text


def test_the_same_suggestion_is_not_repeated():
    out = _ask(_rt(), sent_keys=("task:1",))
    assert out.send is False


def test_nothing_is_executed_by_the_suggestion_itself():
    rt = _rt()
    before = rt.pipeline.store.list()
    out = _ask(rt)
    assert out.send is True
    assert rt.pipeline.store.list() == before
    assert rt.approvals.pending() == []


PERSON = "person-a"


def test_offer_opens_a_request_and_execution_needs_a_clear_yes():
    rt = _rt()
    request_id = rt.offer(_ask(rt), person_id=PERSON)
    assert [rid for rid, _ in rt.approvals.pending()] == [request_id]
    with pytest.raises(proactive.ApprovalError):
        rt.approvals.accept(request_id, confirmed=False)
    proposal = rt.approvals.accept(request_id, confirmed=True, person_id=PERSON)
    assert "مراجعة النحو" in proposal.action


def test_a_request_cannot_be_used_twice():
    rt = _rt()
    request_id = rt.offer(_ask(rt), person_id=PERSON)
    rt.approvals.accept(request_id, confirmed=True, person_id=PERSON)
    with pytest.raises(proactive.ApprovalError):
        rt.approvals.accept(request_id, confirmed=True, person_id=PERSON)


def test_declined_request_is_gone():
    rt = _rt()
    request_id = rt.offer(_ask(rt), person_id=PERSON)
    rt.approvals.decline(request_id)
    with pytest.raises(proactive.ApprovalError):
        rt.approvals.accept(request_id, confirmed=True, person_id=PERSON)


def test_no_offer_when_the_decision_was_no():
    rt = _rt()
    with pytest.raises(proactive.ApprovalError):
        rt.offer(proactive.Decision(False, "ساعات هدوء"))


# ------------------------------------------------ تقوية بوابة الموافقة
def test_request_ids_are_random_not_sequential():
    first = proactive.Approvals()
    second = proactive.Approvals()
    # d14-9: الطلب بقى لازم يكون ليه صاحب، فالتوقيع اتغير (الرقم العشوائي زي ما هو).
    a = first.open(proactive.Proposal("k1", "نص", "فعل"), person_id="p")
    b = second.open(proactive.Proposal("k1", "نص", "فعل"), person_id="p")
    assert a != b and a != "req-1" and len(a) > 10


def test_another_person_cannot_accept_the_request():
    approvals = proactive.Approvals()
    rid = approvals.open(proactive.Proposal("k", "نص", "فعل"), person_id="person-a")
    with pytest.raises(proactive.ApprovalError):
        approvals.accept(rid, confirmed=True, person_id="person-b")


def test_the_owner_can_accept_it():
    approvals = proactive.Approvals()
    rid = approvals.open(proactive.Proposal("k", "نص", "فعل"), person_id="person-a")
    assert approvals.accept(rid, confirmed=True, person_id="person-a").action == "فعل"


def test_an_expired_request_is_refused():
    from datetime import datetime, timedelta

    approvals = proactive.Approvals(ttl_minutes=15)
    start = datetime(2026, 12, 13, 12, 0)
    rid = approvals.open(proactive.Proposal("k", "نص", "فعل"), person_id="p", now=start)
    with pytest.raises(proactive.ApprovalError):
        approvals.accept(rid, confirmed=True, person_id="p", now=start + timedelta(minutes=16))


def test_a_request_inside_its_window_works():
    from datetime import datetime, timedelta

    approvals = proactive.Approvals(ttl_minutes=15)
    start = datetime(2026, 12, 13, 12, 0)
    rid = approvals.open(proactive.Proposal("k", "نص", "فعل"), person_id="p", now=start)
    assert approvals.accept(rid, confirmed=True, person_id="p",
                            now=start + timedelta(minutes=5))
