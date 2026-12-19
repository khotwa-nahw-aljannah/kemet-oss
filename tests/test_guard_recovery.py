"""التحديث بيتحجز قبل المعالجة، وبيتحرر لو المعالجة فشلت — مفيش رسالة ضايعة."""
from __future__ import annotations

import threading

from kemet_ext import channel, identity, webhook_guard


def _guard(**kw):
    return webhook_guard.Guard(open_bot=True, **kw)


def test_a_failed_update_can_be_retried():
    guard = _guard()
    assert guard.accept("u-1", "p").allowed
    guard.finish("u-1", ok=False)
    assert guard.accept("u-1", "p").allowed


def test_a_successful_update_is_not_handled_twice():
    guard = _guard()
    assert guard.accept("u-1", "p").allowed
    guard.finish("u-1", ok=True)
    assert guard.accept("u-1", "p").reason == "duplicate"


def test_quota_is_refunded_when_processing_fails():
    guard = _guard(per_person_daily=1)
    assert guard.accept("u-1", "p").allowed
    guard.finish("u-1", ok=False)
    assert guard.accept("u-2", "p").allowed


def test_two_threads_cannot_both_claim_the_same_update():
    guard = _guard()
    results = []

    def claim():
        results.append(guard.accept("same", "p").allowed)

    threads = [threading.Thread(target=claim) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count(True) == 1


def test_the_pipeline_releases_a_message_when_the_handler_blows_up():
    class Broken:
        def list(self):
            raise RuntimeError("القاعدة وقعت")

    guard = _guard()
    pipe = channel.Pipeline(guard=guard, identity=identity.IdentityMap(), store=Broken())
    out = pipe.handle(channel.Inbound("telegram", "555555", "u-1", "اعمل مهمة مراجعة بكرة"))
    assert out.dropped.startswith("عطل") and not out.sendable

    retry = channel.Pipeline(guard=guard, identity=identity.IdentityMap())
    assert retry.handle(
        channel.Inbound("telegram", "555555", "u-1", "12 + 30 * 2")).sendable


def test_a_finished_message_stays_finished_after_a_restart_of_the_pipeline():
    guard = _guard()
    pipe = channel.Pipeline(guard=guard, identity=identity.IdentityMap())
    assert pipe.handle(channel.Inbound("telegram", "555555", "u-1", "12 + 30 * 2")).sendable
    again = channel.Pipeline(guard=guard, identity=identity.IdentityMap())
    assert again.handle(channel.Inbound("telegram", "555555", "u-1", "12 + 30 * 2")).dropped == "duplicate"
