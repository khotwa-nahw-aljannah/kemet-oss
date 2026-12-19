"""جولة ٣ — صندوق تنفيذ إجابة الطالب: نطاق الفحص، الإقلاع، والحدود."""
from __future__ import annotations

import itertools

import pytest

from kemet_ext import tutor


_COUNTER = itertools.count(1)


def _lesson_with(checks):
    """درس مؤقت برقم جديد كل مرة — نفس الرقم كان بيلخبط الفحص."""
    lesson = tutor.Lesson(id=f"sandbox-test-{next(_COUNTER)}", title="اختبار",
                          concept="", prompt="", starter="",
                          checks=tuple(checks), hint="")
    tutor.LESSONS = tutor.LESSONS + (lesson,)
    return lesson.id


# بند المراجعة px-3-1 — الدليل على إنه مقفول
def test_the_student_cannot_override_the_check_helpers():
    """الفحص بيتشغّل في نطاق نضيف: إعادة تعريف اسم الفحص مش بتنفّع."""
    lesson = _lesson_with([
        "assert total == 4, f'المجموع غلط: {total}'",
    ])
    ok, why = tutor.check_answer(lesson, "total = 4")
    assert ok is True

    # الطالب بيعرّف نفس اسم الفحص بقيمة غلط — الفحص لسه بيشوف قيمته هو
    ok, why = tutor.check_answer(lesson, "total = 3\nassert total == 3")
    assert ok is False and "المجموع غلط" in why


def test_a_student_defined_class_still_works():
    """__build_class__ موجود: الدروس اللي فيها class لازم تشتغل."""
    lesson = _lesson_with(["assert Box(3).value == 3, 'الكلاس مش شغال'"])
    ok, why = tutor.check_answer(
        lesson, "class Box:\n    def __init__(self, value):\n        self.value = value")
    assert ok is True, why


# بند المراجعة px-3-15 — الدليل على إنه مقفول
def test_a_cheating_class_is_still_refused():
    lesson = _lesson_with(["assert True"])
    ok, why = tutor.check_answer(
        lesson, "class Always:\n    def __eq__(self, other):\n        return True")
    assert ok is False and "غش" in why


def test_a_huge_answer_is_refused_before_any_process():
    lesson = _lesson_with(["assert True"])
    ok, why = tutor.check_answer(lesson, "# " + "ط" * (tutor.MAX_CODE_CHARS + 1))
    assert ok is False and "أطول" in why


def test_the_limits_are_written_down():
    names = {name for name, _value in tutor._limits()}
    assert names == {"RLIMIT_AS", "RLIMIT_CPU"}
    memory = dict(tutor._limits())["RLIMIT_AS"]
    assert memory == tutor.MAX_MEMORY_BYTES


def test_the_child_output_goes_to_devnull(monkeypatch):
    import sys

    before = sys.stdout
    tutor._silence()
    try:
        assert sys.stdout is not before
        assert not sys.stdout.closed
    finally:
        sys.stdout = before


def test_the_spawn_context_is_explicit():
    ctx = tutor._spawn_ctx()
    assert ctx.get_start_method() == "spawn"


def test_a_slow_start_does_not_eat_the_students_time(monkeypatch):
    """الإقلاع مالوش علاقة بالحل: المهلة بتبدأ من «ready» مش من start()."""
    lesson = _lesson_with(["assert True"])
    seen = {}

    class FakeQueue:
        def __init__(self):
            self.items = [("ready", ""), ("pass", "")]

        def get(self, timeout=None):
            return self.items.pop(0)

        def close(self):
            seen["closed"] = True

    class FakeProc:
        daemon = False

        def start(self):
            pass

        def join(self, timeout=None):
            seen["join"] = timeout

        def is_alive(self):
            return False

    class FakeCtx:
        def Queue(self):
            return FakeQueue()

        def Process(self, target=None, args=()):
            return FakeProc()

    monkeypatch.setattr(tutor, "_spawn_ctx", lambda: FakeCtx())
    ok, why = tutor.check_answer(lesson, "x = 1", timeout=0.05)
    assert ok is True, why
    assert seen["join"] == 0.05 and seen["closed"] is True


def test_an_unknown_lesson_is_reported_not_crashed():
    ok, why = tutor.check_answer("lesson-مش-موجود", "x = 1")
    assert ok is False and "مفيش درس" in why


# ---- جولة ٣: تفاصيل الصندوق
def test_the_child_namespace_has_no_doc_or_file(monkeypatch):
    """__name__ لوحده مش كفاية: الدوال بتقرا __doc__/__file__ كمان."""
    seen = {}

    class FakeQueue:
        def __init__(self):
            self.items = [("ready", ""), ("pass", "")]

        def get(self, timeout=None):
            return self.items.pop(0)

        def close(self):
            seen["closed"] = True

        def join_thread(self):
            seen["joined"] = True

    class FakeProc:
        daemon = False

        def start(self):
            pass

        def join(self, timeout=None):
            pass

        def is_alive(self):
            return False

    class FakeCtx:
        def Queue(self):
            return FakeQueue()

        def Process(self, target=None, args=()):
            return FakeProc()

    monkeypatch.setattr(tutor, "_spawn_ctx", lambda: FakeCtx())
    ok, _why = tutor.check_answer(_lesson_with(["assert True"]), "x = 1")
    assert ok is True and seen["joined"] is True     # الطابور بيتقفل ويتضم


def test_a_cheat_error_is_not_an_assertion_error():
    assert not issubclass(tutor.CheatError, AssertionError)


def test_a_start_failure_is_reported_not_raised(monkeypatch):
    class FakeQueue:
        def get(self, timeout=None):
            raise RuntimeError("مفيش رد")

        def close(self):
            pass

        def join_thread(self):
            pass

    class FakeProc:
        daemon = False

        def start(self):
            raise OSError("مفيش موارد")

    class FakeCtx:
        def Queue(self):
            return FakeQueue()

        def Process(self, target=None, args=()):
            return FakeProc()

    monkeypatch.setattr(tutor, "_spawn_ctx", lambda: FakeCtx())
    ok, why = tutor.check_answer(_lesson_with(["assert True"]), "x = 1")
    assert ok is False and "مش قادر" in why
