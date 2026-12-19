"""المبادرة: الباب مقفول، والضوابط مكتوبة، والسبب دايمًا معروف."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from kemet_ext import proactive

NOW = datetime(2026, 12, 13, 15, 0, tzinfo=timezone.utc)
OPEN = {proactive.FLAG: "1"}


def cand(text="مذاكرة الفيزياء", kind="task_due", due=None, key="k1"):
    return proactive.Candidate(kind, text, due, key)


def test_the_feature_is_closed_by_default():
    assert proactive.enabled({}) is False
    assert proactive.enabled(None) is False
    assert proactive.enabled({proactive.FLAG: "0"}) is False
    assert proactive.enabled({proactive.FLAG: "yes"}) is False


def test_the_feature_opens_only_with_an_explicit_one():
    assert proactive.enabled(OPEN) is True


def test_nothing_is_sent_while_closed():
    decision = proactive.decide(NOW, candidates=[cand()], env={})
    assert decision.send is False
    assert decision.reason == "المبادرة مقفولة"


def test_quiet_hours_block_even_with_a_reason():
    night = datetime(2026, 12, 13, 23, 30, tzinfo=timezone.utc)
    decision = proactive.decide(night, candidates=[cand()], env=OPEN)
    assert decision.send is False and decision.reason == "ساعات هدوء"


def test_morning_is_outside_quiet_hours():
    assert proactive.in_quiet_hours(NOW) is False
    assert proactive.in_quiet_hours(datetime(2026, 12, 13, 3, 0)) is True


def test_a_daily_cap_stops_the_second_message():
    decision = proactive.decide(NOW, candidates=[cand()], sent_today=1, env=OPEN)
    assert decision.send is False and decision.reason == "وصلنا سقف اليوم"


def test_a_minimum_gap_between_messages():
    decision = proactive.decide(NOW, candidates=[cand()],
                                last_proactive_at=NOW - timedelta(minutes=30), env=OPEN)
    assert decision.send is False and decision.reason == "قريب من آخر مرة"


def test_recent_user_activity_delays_the_message():
    decision = proactive.decide(NOW, candidates=[cand()],
                                last_user_message_at=NOW - timedelta(minutes=10), env=OPEN)
    assert decision.send is False


def test_with_nothing_worth_saying_it_stays_quiet():
    decision = proactive.decide(NOW, candidates=[], env=OPEN)
    assert decision.send is False and decision.reason == "مفيش حاجة تستاهل"


def test_a_due_candidate_is_sent_with_its_words():
    decision = proactive.decide(NOW, candidates=[cand(due=NOW - timedelta(minutes=5))], env=OPEN)
    assert decision.send is True
    assert decision.candidate is not None
    assert "الفيزياء" in decision.text


def test_a_future_candidate_is_not_used_yet():
    decision = proactive.decide(NOW, candidates=[cand(due=NOW + timedelta(hours=3))], env=OPEN)
    assert decision.send is False


def test_the_same_thing_is_never_said_twice():
    decision = proactive.decide(NOW, candidates=[cand(due=NOW - timedelta(hours=1))],
                                sent_keys=("k1",), env=OPEN)
    assert decision.send is False and decision.reason == "قلناها قبل كده"


def test_a_task_without_a_due_time_is_not_announced_as_due():
    decision = proactive.decide(NOW, candidates=[cand()], env=OPEN)
    assert decision.send is False and decision.reason == "مفيش حاجة تستاهل"


def test_opener_reads_like_a_person():
    assert "فاكر" in proactive.opener(cand())
    assert "وقت المذاكرة" in proactive.opener(cand(kind="study_slot"))
    assert proactive.opener(cand(kind="reminder")).startswith("تذكير")


def test_candidates_come_from_open_tasks_only():
    class T:
        def __init__(self, tid, title, due, status="new"):
            self.id, self.title, self.due, self.status = tid, title, due, status

    tasks = [T("1", "مذاكرة", NOW.isoformat()), T("2", "خلصت", NOW.isoformat(), "done")]
    found = proactive.candidates_from_tasks(tasks, NOW)
    assert [c.key for c in found] == ["task:1"]


def test_a_task_without_a_time_is_still_a_candidate():
    class T:
        id, title, due, status = "3", "شغل", None, "new"

    found = proactive.candidates_from_tasks([T()], NOW)
    assert found[0].due_at is None


def test_the_flag_is_read_from_the_environment_only(monkeypatch):
    monkeypatch.delenv(proactive.FLAG, raising=False)
    assert proactive.enabled() is False
