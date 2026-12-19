"""دفعة تالتة: تنفيذ صادق، ملاحظات مشوّهة، وملخصات مش مكررة."""
from __future__ import annotations

import pytest

from kemet_ext import durable_memory, executor, memory_write, tasks


# ------------------------------------------------------- px-2-7
def _task_store(tmp_path):
    return tasks.TaskStore(str(tmp_path / "t.sqlite"))


def test_a_blocked_task_is_reactivated_and_finished(tmp_path):
    store = _task_store(tmp_path)
    task = store.create("مهمة")
    store.update_status(task.id, "active")
    store.update_status(task.id, "blocked")

    run = executor.Executor(tools={"a": lambda **_: "تمام"},
                            verifiers={"a": lambda out: out == "تمام"}, store=store)
    report = run.run(task.id, [executor.Step(key="s", action="a")])
    assert report.done is True
    assert store.get(task.id).status == "done"


def test_a_done_task_is_not_rerun(tmp_path):
    store = _task_store(tmp_path)
    task = store.create("مهمة")
    store.update_status(task.id, "active")
    store.update_status(task.id, "done")
    run = executor.Executor(tools={"a": lambda **_: "تمام"},
                            verifiers={"a": lambda out: True}, store=store)
    report = run.run(task.id, [executor.Step(key="s", action="a")])
    assert report.done is False and "done" in report.reason


# ------------------------------------------------------- px-2-8
def test_a_crashing_verifier_does_not_escape_the_run():
    def verifier(_outcome):
        raise AttributeError("الفاحص وقع")

    run = executor.Executor(tools={"a": lambda **_: None}, verifiers={"a": verifier})
    report = run.run("t1", [executor.Step(key="s", action="a")])
    assert report.done is False
    assert "الفاحص" in (report.reason or "") or "وقع" in (report.reason or "")


# ------------------------------------------------------- px-2-17
def test_saving_a_name_is_not_chopped():
    note = memory_write.make_note("احفظ انا اسمي أحمد")
    assert note.text == "انا اسمي أحمد"


def test_saving_with_li_and_that_works():
    assert memory_write.make_note("احفظلي إن العيد يوم الخميس").text == "العيد يوم الخميس"
    assert memory_write.make_note("سجل ان موعد الدكتور بكرة").text == "موعد الدكتور بكرة"


def test_a_word_that_merely_starts_with_the_marker_is_not_a_note():
    assert memory_write.looks_like_save("احفظت الدرس") is False


# ------------------------------------------------------- px-2-18
def test_a_rollup_does_not_repeat_the_same_records():
    memory = durable_memory.DurableMemory()
    for index in range(6):
        memory.add("note", f"ملاحظة قديمة {index}",
                   at="2020-01-01T00:00:00+00:00")
    first = memory.rollup(days=30)
    assert first is not None and "أول 5 من 6" in first.text
    assert memory.rollup(days=30) is None          # مفيش جديد يتلخّص


def test_rollups_are_not_counted_as_old_records():
    memory = durable_memory.DurableMemory()
    memory.add("note", "قديمة", at="2020-01-01T00:00:00+00:00")
    memory.rollup(days=30)
    assert all(record.kind != "summary"
               for record in memory.old_records(days=30))
