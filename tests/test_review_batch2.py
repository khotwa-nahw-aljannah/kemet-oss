"""دفعة تانية من المتوسط: سياق، مبادرة، ومهام آمنة للتزامن."""
from __future__ import annotations

import threading

import pytest

from kemet_ext import assemble, proactive, tasks
from kemet_ext.context_budget import ContextBuilder, tokens


# ------------------------------------------------------- px-2-10
def test_the_estimator_counts_arabic_characters_not_words():
    assert tokens("سؤال") > 1
    assert tokens("") == 1


def test_guidance_is_never_silently_dropped():
    b = ContextBuilder(ceiling=20)
    b.add("guidance", "متقولش حاجة من غير مصدر")
    b.add("memory", "ذاكرة " * 300)
    out = b.build(current_turn="سؤال طويل " * 40)
    assert "متقولش حاجة من غير مصدر" in out["text"]
    assert out["truncated"] is True


def test_a_dropped_section_stops_the_lower_ones():
    b = ContextBuilder(ceiling=12)
    b.add("memory", "ذاكرة طويلة جدا " * 5)
    b.add("tools", "أداة")
    assert "أداة" not in b.build(current_turn="سؤال")["text"]


# ------------------------------------------------------- px-2-14
def test_the_env_opens_proactivity_and_the_code_cannot():
    off = assemble.build({}, open_bot=True, proactive_flag=True)
    on = assemble.build({proactive.FLAG: "1"}, open_bot=True)
    assert off.proactive_on is False
    assert on.proactive_on is True


def test_suggest_uses_the_real_env(monkeypatch):
    rt = assemble.build({proactive.FLAG: "1"}, open_bot=True)
    rt.env[proactive.FLAG] = "0"          # البيئة اتقفلت بعد التشغيل
    out = rt.suggest(__import__("datetime").datetime(2026, 12, 13, 15, 0))
    assert out.send is False


# ------------------------------------------------------- px-2-16
def test_parallel_writes_do_not_crash(tmp_path):
    store = tasks.TaskStore(str(tmp_path / "t.sqlite"))
    errors = []

    def add(index):
        try:
            store.create(f"مهمة {index}")
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=add, args=(i,)) for i in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(store.list()) == 20


def test_a_long_note_is_refused(tmp_path):
    store = tasks.TaskStore(str(tmp_path / "t.sqlite"))
    task = store.create("مهمة")
    with pytest.raises(tasks.TaskError):
        store.add_note(task.id, "ط" * (tasks.MAX_NOTE + 1))


def test_a_bad_due_is_refused():
    store = tasks.TaskStore()
    with pytest.raises(tasks.TaskError):
        store.create("مهمة", due="بكرة الصبح")


def test_a_good_due_is_accepted():
    store = tasks.TaskStore()
    assert store.create("مهمة", due="2026-12-20 09:00").due == "2026-12-20 09:00"


def test_the_number_of_tasks_is_capped(tmp_path):
    store = tasks.TaskStore(str(tmp_path / "t.sqlite"))
    for index in range(tasks.MAX_TASKS_PER_OWNER):
        store.create(f"مهمة {index}")
    with pytest.raises(tasks.TaskError):
        store.create("مهمة زيادة")
