"""نسخة واحدة على نفس القاعدة: قفل بين العمليات."""
from __future__ import annotations

import pytest

from kemet_ext import singleton


def test_the_first_instance_gets_the_lock(tmp_path):
    path = str(tmp_path / "state.sqlite")
    with singleton.InstanceLock(path) as lock:
        assert lock.held is True


def test_a_second_instance_is_refused_while_the_first_holds_it(tmp_path):
    path = str(tmp_path / "state.sqlite")
    first = singleton.InstanceLock(path).acquire()
    try:
        with pytest.raises(singleton.AlreadyRunning):
            singleton.InstanceLock(path).acquire()
        assert singleton.is_held(path) is True
    finally:
        first.release()
    assert singleton.is_held(path) is False


def test_the_lock_is_released_when_the_block_ends(tmp_path):
    path = str(tmp_path / "state.sqlite")
    with singleton.InstanceLock(path):
        pass
    second = singleton.InstanceLock(path).acquire()
    second.release()
    assert second.held is False


def test_different_paths_do_not_block_each_other(tmp_path):
    one = singleton.InstanceLock(str(tmp_path / "a.sqlite")).acquire()
    two = singleton.InstanceLock(str(tmp_path / "b.sqlite")).acquire()
    one.release()
    two.release()


# px3-15 — رقم لوحده مش جملة خبرية
def test_a_lone_number_is_not_a_declarative_claim():
    from kemet_ext import claim_guard as cg

    assert cg.is_declarative("٥٠") is False
    assert cg.is_declarative("سعر الكتاب ٥٠ جنيه") is True


# px3-4 — التحقق من المصدر بيلاقي الرسالة الصح لنفس الشخص
def test_source_verification_is_per_person(tmp_path):
    from kemet_ext import companion_memory as cm

    mem = cm.CompanionMemory(str(tmp_path / "mem.db"), key=bytes(range(32)))
    mem.add_message("p1", "user", "اسمي أحمد", message_id="m1")
    mem.add_message("p2", "user", "اسمي محمود", message_id="m1")
    fact = mem.remember("p1", "الاسم", "أحمد", source_message_id="m1")
    assert fact.value == "أحمد"
    assert mem.facts("p2") == []          # حقيقة p1 مش عند p2
