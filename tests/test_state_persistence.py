"""المبادرة والتذكيرات بتفتكر بعد القفل — مفيش تكرار ولا سقف بيتصفّر."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from kemet_ext import proactive, reminders, state

KEY = bytes(range(32))
FLAG = {proactive.FLAG: "1"}


def _store(tmp_path, name="state.sqlite"):
    return state.StateStore(str(tmp_path / name), key=KEY)


def _due(moment, key="task:1"):
    return proactive.Candidate("task_due", "مراجعة النحو",
                               due_at=moment - timedelta(hours=1), key=key)


def test_the_daily_cap_survives_a_restart(tmp_path):
    db = str(tmp_path / "s.sqlite")
    moment = datetime(2026, 12, 13, 15, 0)
    first = proactive.Remembered(state.StateStore(db, key=KEY))
    decision = first.decide_for("person-a", moment, candidates=(_due(moment),), env=FLAG)
    assert decision.send
    # d14-5: التسجيل بيحصل بعد الإرسال الفعلي، مش جوه القرار.
    first.record_sent("person-a", decision, moment)

    again = proactive.Remembered(state.StateStore(db, key=KEY))
    out = again.decide_for("person-a", moment + timedelta(minutes=10),
                           candidates=(_due(moment + timedelta(minutes=10)),), env=FLAG)
    assert out.send is False and "سقف" in out.reason


def test_the_same_suggestion_is_not_repeated_after_a_restart(tmp_path):
    db = str(tmp_path / "s.sqlite")
    moment = datetime(2026, 12, 13, 15, 0)
    first = proactive.Remembered(state.StateStore(db, key=KEY))
    decision = first.decide_for("p", moment, candidates=(_due(moment),), env=FLAG)
    assert decision.send
    first.record_sent("p", decision, moment)

    # تاني يوم: السقف بيتصفّر، بس نفس الاقتراح مابيتقالش تاني
    again = proactive.Remembered(state.StateStore(db, key=KEY))
    tomorrow = moment + timedelta(days=1)
    out = again.decide_for("p", tomorrow, candidates=(_due(tomorrow),), env=FLAG)
    assert out.send is False and out.reason == "قلناها قبل كده"


def test_the_state_is_per_person(tmp_path):
    db = str(tmp_path / "s.sqlite")
    moment = datetime(2026, 12, 13, 15, 0)
    remembered = proactive.Remembered(state.StateStore(db, key=KEY))
    assert remembered.decide_for("a", moment, candidates=(_due(moment),), env=FLAG).send
    out = remembered.decide_for("b", moment + timedelta(minutes=1),
                                candidates=(_due(moment),), env=FLAG)
    assert out.send is True          # شخص تاني ليه سقفه


def test_a_reminder_does_not_fire_twice_after_a_restart(tmp_path):
    db = str(tmp_path / "s.sqlite")
    store = state.StateStore(db, key=KEY)
    moment = datetime(2026, 12, 13, 9, 5)
    reminder = reminders.Reminder(id="r1", text="مذاكرة", kind="daily", hour=9)

    first = reminders.RememberedReminders(store)
    assert first.fire("p", reminder, moment) is not None

    reloaded = reminders.RememberedReminders(state.StateStore(db, key=KEY))
    fresh = reminders.Reminder(id="r1", text="مذاكرة", kind="daily", hour=9)
    reloaded.load("p", fresh)
    assert reminders.due(fresh, moment) is False


def test_the_state_file_has_no_plain_text(tmp_path):
    db = tmp_path / "s.sqlite"
    store = state.StateStore(str(db), key=KEY)
    store.set("p", "proactive", {"sent_keys": ["task:سري-جدا"], "sent_today": 1})
    assert "سري-جدا".encode("utf-8") not in db.read_bytes()


def test_a_wrong_key_is_refused(tmp_path):
    db = str(tmp_path / "s.sqlite")
    state.StateStore(db, key=KEY).set("p", "x", {"a": 1})
    with pytest.raises(state.StateError):
        state.StateStore(db, key=bytes(32)).get("p", "x")


def test_a_key_is_required(tmp_path):
    with pytest.raises(state.StateError):
        state.StateStore(str(tmp_path / "x.sqlite"), key=b"")


def test_assemble_wires_the_persisted_state(tmp_path):
    from kemet_ext import assemble

    db = str(tmp_path / "s.sqlite")
    env = {"KEMET_STATE_DB": db, "KEMET_DATA_KEY": "ab" * 32,
           proactive.FLAG: "1", "KEMET_TIMEZONE": "Africa/Cairo"}
    moment = datetime(2026, 12, 13, 15, 0)
    first = assemble.build(env, open_bot=True)
    assert first.state is not None and first.proactive_memory is not None
    suggested = first.suggest_for("p", moment, candidates=(_due(moment),))
    assert suggested.send
    # d14-5: الإرسال بيتسجل بعد نجاحه — نفس اللي بيحصل في التشغيل الحقيقي.
    first.proactive_memory.record_sent("p", suggested, moment)

    again = assemble.build(env, open_bot=True)
    out = again.suggest_for("p", moment + timedelta(minutes=5),
                            candidates=(_due(moment + timedelta(minutes=5)),))
    assert out.send is False
