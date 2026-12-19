"""تصنيف المهمة: جهاز ولا سيرفر، والتصنيف بيتقال قبل البدء."""
from __future__ import annotations

from kemet_ext import task_class as tc


def test_a_mouse_task_needs_the_device():
    kind = tc.classify("افتح البرنامج واضغط على زرار الحفظ")
    assert kind.kind == "device" and kind.needs_device is True


def test_a_web_task_runs_on_the_server():
    kind = tc.classify("ابحث لي عن سعر الجهاز ولخّص النتايج")
    assert kind.kind == "server" and kind.needs_device is False


def test_an_unclear_task_defaults_to_the_device():
    kind = tc.classify("اعمل الحاجة اللي قلتلك عليها")
    assert kind.needs_device is True
    assert "بنفترض" in kind.reason


def test_a_device_task_waits_for_a_locked_machine():
    assert tc.classify("اضغط على الشاشة").blocks_on_locked_device is True


def test_a_server_task_does_not_wait():
    assert tc.classify("ابحث في الويب").blocks_on_locked_device is False


def test_the_type_is_announced_before_starting():
    assert "جهازك" in tc.classify("اضغط على زرار").announce()
    assert "السيرفر" in tc.classify("ابحث في الويب").announce()


def test_the_server_never_reads_personal_files():
    allowed, why = tc.server_allowed("لخّص ملفاتي من جهازي")
    assert allowed is False
    assert "شخصية" in why or "جهازك" in why


def test_the_server_is_allowed_for_public_work():
    allowed, _why = tc.server_allowed("ابحث عن أسعار الكتب")
    assert allowed is True


def test_a_late_task_says_so():
    note = tc.Queued("اضغط على زرار", due_at="2026-12-13T19:00").late_note()
    assert "اتأخرت" in note
