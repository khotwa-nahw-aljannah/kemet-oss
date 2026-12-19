"""لفّة المراجعة التانية: اللي لقيته بنفسي في الملفات الجديدة."""
from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from kemet_ext import durable_memory, proactive, state

KEY = bytes(range(32))


# ١) الملخصات مايتكرّروش بعد إعادة التشغيل
def test_a_rollup_does_not_repeat_after_a_restart(tmp_path):
    db = tmp_path / "m.sqlite"
    first = durable_memory.DurableMemory(str(db), key=KEY)
    first.add("note", "قديمة", at="2020-01-01T00:00:00+00:00")
    assert first.rollup(days=30) is not None

    again = durable_memory.DurableMemory(str(db), key=KEY)
    assert again.rollup(days=30) is None          # اتلخّصت خلاص


# ٢) الحالة التالفة مابتوقعش المبادرة
def test_a_corrupt_state_does_not_crash_the_suggestion(tmp_path):
    db = str(tmp_path / "s.sqlite")
    store = state.StateStore(db, key=KEY)
    store.set("p", "proactive", {"sent_today": 1})
    store._db.execute("UPDATE state SET sealed=? WHERE name='proactive'", ("تالف".encode("utf-8"),))
    store._db.commit()

    remembered = proactive.Remembered(store)
    moment = datetime(2026, 12, 13, 15, 0)
    cand = proactive.Candidate("task_due", "مذاكرة", due_at=moment - timedelta(hours=1))
    out = remembered.decide_for("p", moment, candidates=(cand,), env={proactive.FLAG: "1"})
    # d14-8: الحالة التالفة = مش مقروءة. مقفول على الفشل: مفيش اقتراح،
    # بدل ما نبدأ من صفر ونبعت اقتراح تاني في نفس اليوم.
    assert out.send is False
    assert "الحالة مش متاحة" in out.reason


# ٣) الكتابة المتوازية في الحالة مابتكسرش
def test_parallel_state_writes_are_safe(tmp_path):
    import threading

    store = state.StateStore(str(tmp_path / "s.sqlite"), key=KEY)
    errors = []

    def write(index):
        try:
            store.set("p", f"k{index}", {"n": index})
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=write, args=(i,)) for i in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert store.get("p", "k7") == {"n": 7}


# ٤) البحث موصول بالمسار، والنتايج بتبقى مصادر
def test_search_results_become_citations():
    from kemet_ext import entry, websearch

    seen = {}

    def search(query):
        seen["query"] = query
        return websearch.Outcome(True, [websearch.Result("نحو", "https://example.com/n",
                                                         "الفاعل مرفوع", "wikipedia-ar")],
                                 ("wikipedia-ar",))

    def model(prompt):
        seen["prompt"] = prompt
        return "الفاعل مرفوع دايمًا."

    answer = entry.respond("ابحث عن الفاعل", model=model, search=search)
    assert seen["query"] == "ابحث عن الفاعل"
    assert "مصادر" in seen["prompt"]
    assert "https://example.com/n" in answer.text
    assert any("مصادر" in note for note in answer.notes)


# بند المراجعة px-3-13 — الدليل على إنه مقفول
def test_a_failed_search_is_reported_not_hidden():
    from kemet_ext import entry, websearch

    def search(_query):
        return websearch.Outcome(False, [], (), "فشل الاتصال")

    answer = entry.respond("ابحث عن الفاعل", model=lambda p: "تمام", search=search)
    assert any("مجابش نتايج" in note for note in answer.notes)
    assert "https://" not in answer.text


def test_a_search_that_raises_does_not_break_the_reply():
    from kemet_ext import entry

    def search(_query):
        raise RuntimeError("واقع")

    answer = entry.respond("ابحث عن الفاعل", model=lambda p: "تمام", search=search)
    assert answer.source == "model"
    assert any("البحث وقع" in note for note in answer.notes)


def test_without_search_nothing_changes():
    from kemet_ext import entry

    answer = entry.respond("ابحث عن الفاعل", model=lambda p: "تمام")
    assert "مصادر" not in answer.text


# ٥) البحث بيتجهّز من الإقلاع، وبيقدر يتقفل بالبيئة
def test_search_is_wired_at_startup():
    from kemet_ext import assemble

    rt = assemble.build({}, open_bot=True)
    assert rt.pipeline.search is not None


def test_search_can_be_switched_off():
    from kemet_ext import assemble

    rt = assemble.build({"KEMET_SEARCH": "0"}, open_bot=True)
    assert rt.pipeline.search is None


def test_fetch_json_maps_failures_to_known_kinds():
    import io
    import urllib.error

    from kemet_ext import transport_http
    from kemet_ext.providers import ProviderError

    def ok_opener(_request, timeout=None):
        return io.BytesIO(b'{"a": 1}')

    assert transport_http.fetch_json(opener=ok_opener)("https://x") == {"a": 1}

    def boom(_request, timeout=None):
        raise urllib.error.URLError("مقطوع")

    with pytest.raises(ProviderError):
        transport_http.fetch_json(opener=boom)("https://x")
