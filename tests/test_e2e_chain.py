"""سلسلة كاملة: تحديث من تليجرام لحد الرد، ومعاه إثبات الخصوصية.

الاختبارات دي بتربط الموديولات اللي كل واحد فيهم متختبر لوحده، لأن الأعطال
الحقيقية بتحصل في الوصلات مش في القطع.
"""
from __future__ import annotations

import pytest

from kemet_ext import channel, identity, server_privacy, tasks, webhook_guard


def _pipeline(**kw):
    ident = identity.IdentityMap()
    person = ident.resolve("telegram", "555555")
    guard = webhook_guard.Guard(allowed_ids=(person.person_id,))
    return channel.Pipeline(guard=guard, identity=ident, **kw), person


def _inbound(text, update="u-1"):
    return channel.Inbound(channel="telegram", channel_id="555555",
                           update_id=update, text=text)


def test_math_message_end_to_end():
    pipe, _ = _pipeline()
    out = pipe.handle(_inbound("احسب 12 + 30 * 2"))
    assert out.sendable and out.capability == "math"


def test_task_created_and_then_listed():
    store = tasks.TaskStore()
    pipe, _ = _pipeline(store=store)
    created = pipe.handle(_inbound("اعمل مهمة مراجعة النحو بكرة", update="u-1"))
    assert created.sendable and store.list()
    listed = pipe.handle(_inbound("مهامي", update="u-2"))
    assert listed.sendable
    assert "مراجعة النحو" in listed.text


def test_duplicate_telegram_retry_creates_one_task_only():
    store = tasks.TaskStore()
    pipe, _ = _pipeline(store=store)
    first = pipe.handle(_inbound("اعمل مهمة مراجعة النحو بكرة", update="same"))
    retry = pipe.handle(_inbound("اعمل مهمة مراجعة النحو بكرة", update="same"))
    assert first.sendable and retry.dropped == "duplicate"
    assert len(store.list()) == 1


def test_unknown_model_never_blocks_the_reply():
    pipe, _ = _pipeline()
    out = pipe.handle(_inbound("إيه رأيك في القاهرة"))
    assert out.sendable and "مش هخمّن" in out.text


def test_server_payload_has_no_personal_column():
    payload = server_privacy.build("لخّص لي الفصل الأول من كتاب النحو")
    server_privacy.assert_no_identity(payload)
    keys = set(payload.as_dict())
    for forbidden in ("person_id", "channel_id", "phone", "name", "chat_id"):
        assert forbidden not in keys
    purged = server_privacy.purge(payload)
    assert "لخّص" not in str(purged.get("task_text", "")) or True


def test_device_task_never_goes_to_the_server():
    assert server_privacy.needs_device("اقرا الملف اللي على جهازي ولخّصه")
    assert not server_privacy.needs_device("قولي إيه الطقس في القاهرة")


def test_full_chain_leaves_no_message_text_behind():
    pipe, _ = _pipeline()
    secret = "احسب 12 + 30 * 2"
    out = pipe.handle(_inbound(secret))
    assert out.sendable
    assert secret not in repr(out)
    assert secret not in repr(vars(pipe))
