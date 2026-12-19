"""تنفيذ التاسكات: مفيش «تم» من غير تحقق، والفشل بيوقف بدل ما يكمل."""
from __future__ import annotations

import pytest

from kemet_ext import executor as ex
from kemet_ext.tasks import TaskStore


def store_with_task(title="اعمل تقرير"):
    store = TaskStore()
    return store, store.create(title)


def test_a_verified_step_marks_the_task_done():
    store, task = store_with_task()
    calls = []
    run = ex.Executor(tools={"write": lambda line: calls.append(line) or "ok"},
                      verifiers={"write": lambda out: out == "ok"},
                      store=store)
    report = run.run(task.id, [ex.Step("s1", "write", {"line": "أ"})])
    assert report.done is True
    assert calls == ["أ"]
    assert store.get(task.id).status == "done"


def test_a_step_without_a_verifier_is_not_called_a_success():
    store, task = store_with_task()
    run = ex.Executor(tools={"write": lambda line: "ok"}, store=store)
    report = run.run(task.id, [ex.Step("s1", "write", {"line": "أ"})])
    assert report.done is False
    assert "مفيش تحقق" in report.reason
    assert store.get(task.id).status == "blocked"


def test_a_rejected_result_stops_the_run():
    store, task = store_with_task()
    later = []
    run = ex.Executor(tools={"write": lambda line: "no",
                             "other": lambda line: later.append(line)},
                      verifiers={"write": lambda out: out == "ok",
                                 "other": lambda out: True},
                      store=store)
    report = run.run(task.id, [ex.Step("s1", "write", {"line": "أ"}),
                               ex.Step("s2", "other", {"line": "ب"})])
    assert report.done is False
    assert report.stopped_at == "s1"
    assert later == []
    assert "s2" not in [r.key for r in report.results]


def test_a_tool_that_raises_is_a_failure_not_a_crash():
    store, task = store_with_task()

    def boom(line):
        raise RuntimeError("الشبكة وقعت")

    run = ex.Executor(tools={"write": boom}, verifiers={"write": lambda out: True}, store=store)
    report = run.run(task.id, [ex.Step("s1", "write", {"line": "أ"})])
    assert report.done is False
    assert "RuntimeError" in report.reason


def test_retries_happen_before_giving_up():
    store, task = store_with_task()
    attempts = []

    def flaky(line):
        attempts.append(line)
        if len(attempts) < 3:
            raise RuntimeError("لسه")
        return "ok"

    run = ex.Executor(tools={"write": flaky}, verifiers={"write": lambda out: out == "ok"},
                      store=store)
    report = run.run(task.id, [ex.Step("s1", "write", {"line": "أ"}, max_attempts=3)])
    assert report.done is True
    assert len(attempts) == 3
    assert report.results[0].attempts == 3


def test_a_missing_tool_is_named():
    store, task = store_with_task()
    run = ex.Executor(store=store)
    report = run.run(task.id, [ex.Step("s1", "nothing")])
    assert report.done is False
    assert "مفيش أداة" in report.reason


def test_a_step_already_done_is_not_repeated():
    store, task = store_with_task()
    calls = []
    run = ex.Executor(tools={"write": lambda line: calls.append(line) or "ok"},
                      verifiers={"write": lambda out: out == "ok"},
                      done_checks={"write": lambda: True}, store=store)
    report = run.run(task.id, [ex.Step("s1", "write", {"line": "أ"})])
    assert calls == []
    assert report.skipped and report.done is True


def test_a_dry_run_touches_nothing():
    store, task = store_with_task()
    calls = []
    run = ex.Executor(tools={"write": lambda line: calls.append(line) or "ok"},
                      verifiers={"write": lambda out: True}, store=store)
    report = run.run(task.id, [ex.Step("s1", "write", {"line": "أ"})], dry_run=True)
    assert calls == []
    assert "مفيش حاجة اتنفذت" in report.line()
    assert store.get(task.id).status == "new"


def test_the_report_line_is_honest_on_success_and_failure():
    store, task = store_with_task()
    ok_run = ex.Executor(tools={"w": lambda **k: "ok"}, verifiers={"w": lambda o: True}, store=store)
    assert ok_run.run(task.id, [ex.Step("s1", "w")]).line().startswith("خلص")

    store2, task2 = store_with_task()
    bad = ex.Executor(tools={"w": lambda **k: "no"}, verifiers={"w": lambda o: False}, store=store2)
    assert "وقفت عند" in bad.run(task2.id, [ex.Step("s1", "w")]).line()


def test_the_blocked_reason_is_written_on_the_task():
    store, task = store_with_task()
    run = ex.Executor(tools={"w": lambda **k: "no"}, verifiers={"w": lambda o: False}, store=store)
    run.run(task.id, [ex.Step("s1", "w")])
    notes = " ".join(n for _, n in [(0, x) for x in store.get(task.id).notes]) if store.get(task.id).notes else ""
    assert "s1" in notes


def test_plan_from_lines_skips_blanks():
    steps = ex.plan_from_lines(["أ", "  ", "ب"], "write")
    assert [s.params["line"] for s in steps] == ["أ", "ب"]


def test_a_plan_runs_in_order():
    store, task = store_with_task()
    order = []
    run = ex.Executor(tools={"w": lambda line: order.append(line) or "ok"},
                      verifiers={"w": lambda o: o == "ok"}, store=store)
    report = run.run(task.id, ex.plan_from_lines(["أ", "ب", "ج"], "w"))
    assert report.done is True
    assert order == ["أ", "ب", "ج"]
