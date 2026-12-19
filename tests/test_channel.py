"""اختبارات مسار القناة: تكرار، قايمة، سقف، هوية، ومسح النص."""
from __future__ import annotations

import pytest

from kemet_ext import channel, identity, tasks, webhook_guard


def _pipe(allowed=("telegram:555555",), model=None, store=None, **kw):
    guard = webhook_guard.Guard(allowed_ids=("person-ignored",), open_bot=True, **kw)
    ident = identity.IdentityMap()
    person = ident.resolve(*allowed[0].split(":"))
    guard.allowed_ids = (person.person_id,)
    guard.open_bot = False
    return channel.Pipeline(guard=guard, identity=ident, store=store, model=model), person


def _msg(text="12 + 30 * 2", update="u1", channel_id="555555"):
    return channel.Inbound(channel="telegram", channel_id=channel_id,
                           update_id=update, text=text)


def test_allowed_message_gets_a_reply():
    pipe, _ = _pipe()
    out = pipe.handle(_msg())
    assert out.sendable and out.text and out.source == "fast"


# بند المراجعة px-1-4 — الدليل على إنه مقفول
def test_duplicate_update_is_dropped():
    pipe, _ = _pipe()
    assert pipe.handle(_msg()).sendable
    dup = pipe.handle(_msg())
    assert dup.dropped == "duplicate" and not dup.sendable


def test_stranger_is_dropped_silently():
    pipe, _ = _pipe()
    out = pipe.handle(_msg(channel_id="999999"))
    assert out.dropped == "not_allowed" and out.text == ""


def test_empty_message_costs_no_quota():
    pipe, _ = _pipe()
    assert pipe.handle(_msg(text="   ")).dropped == "فاضي"
    assert pipe.handle(_msg()).sendable


def test_kill_switch_stops_everything():
    pipe, _ = _pipe()
    pipe.guard.kill()
    assert pipe.handle(_msg()).dropped == "killed"


def test_per_person_cap_is_enforced():
    pipe, _ = _pipe(per_person_daily=1)
    assert pipe.handle(_msg(update="a")).sendable
    assert pipe.handle(_msg(update="b")).dropped == "person_limit"


def test_username_is_not_a_key():
    pipe, _ = _pipe()
    out = pipe.handle(_msg(channel_id="@ahmed"))
    assert out.dropped.startswith("هوية") and not out.sendable


def test_message_text_is_not_kept_after_the_reply():
    pipe, _ = _pipe()
    secret = "12 + 30 * 2"
    out = pipe.handle(_msg(text=secret))
    assert secret not in repr(out)
    assert secret not in repr(vars(pipe))


def test_model_path_reports_its_source():
    pipe, _ = _pipe(model=lambda p: "القاهرة كبيرة")
    out = pipe.handle(_msg(text="إيه رأيك في القاهرة"))
    assert out.source == "model" and "القاهرة" in out.text


def test_two_channels_are_two_people_until_linked():
    ident = identity.IdentityMap()
    a = ident.resolve("telegram", "555555")
    b = ident.resolve("whatsapp", "201000000000")
    assert a.person_id != b.person_id
    joined = ident.link(a.person_id, "app", "app-user-1", confirmed=True)
    assert joined.person_id == a.person_id
    with pytest.raises(identity.IdentityError):
        ident.link(a.person_id, "whatsapp", "201000000000", confirmed=True)


def test_design_artifact_passes_through():
    pipe, _ = _pipe()
    out = pipe.handle(_msg(text="صمم لي بوستر مراجعة"))
    assert out.artifact and out.mime.startswith("image/")


def test_task_message_reaches_the_store():
    store = tasks.TaskStore()
    pipe, _ = _pipe(store=store)
    out = pipe.handle(_msg(text="اعمل مهمة مراجعة النحو بكرة"))
    assert out.sendable and store.list()
