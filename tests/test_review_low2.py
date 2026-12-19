"""تفاصيل منخفضة: سقف يومي بيتصفّر، سجل محدود، ومقتطف بدل الملف."""
from __future__ import annotations

import pytest

from kemet_ext import assemble, memory, router as router_mod, server_runtime as sr


# ------------------------------------------------------- px-1-19 / px-2-21
def test_the_daily_counter_can_be_reset():
    catalog = (router_mod.ProviderInfo("a", ("chat",), True, "https://x", daily_limit=1),)
    r = router_mod.Router(catalog=catalog)
    assert r.call("chat", lambda info: "تمام")[0] == "a"
    with pytest.raises(Exception):
        r.call("chat", lambda info: "تمام")
    r.reset_day()
    assert r.call("chat", lambda info: "تمام")[0] == "a"


def test_the_call_log_is_bounded():
    from kemet_ext.providers import Provider, Route

    route = Route("chat")
    route.add(Provider("a", ("chat",)))
    for _ in range(500):
        route.run(lambda info: "ok")
    assert len(route.calls) <= 200


def test_tracking_tools_are_refused_at_startup():
    from kemet_ext.privacy import PrivacyError

    with pytest.raises(PrivacyError):
        assemble.build({"SENTRY_DSN": "https://x@sentry.io/1"}, open_bot=True)


def test_the_tasks_folder_is_created(tmp_path):
    from kemet_ext import tasks

    path = tmp_path / "nested" / "dir" / "tasks.sqlite"
    store = tasks.TaskStore(str(path))
    store.create("مهمة")
    assert path.exists()


def test_finished_jobs_are_cleaned_up():
    runner = sr.Runner(execute=lambda job, step: True)
    runner.add("مهمة")
    runner.run_once(device_online=True, steps=["a"])
    assert runner.cleanup() == 1
    assert runner.jobs == []


def test_only_the_snippet_leaves_the_device():
    job = sr.Job(text="لخّص الفصل الأول", heavy_files=["كتاب.pdf"])
    payload = sr.what_to_send(job, file_text="مقدمة " * 50 + "الفاعل مرفوع", query="الفاعل")
    assert payload["send"] and "الفاعل" in payload["send"][0]["snippet"]
    assert "كتاب.pdf" in payload["keep_on_device"]


def test_nothing_is_sent_when_no_snippet_is_needed():
    job = sr.Job(text="مهمة", heavy_files=["كتاب.pdf"])
    assert sr.what_to_send(job)["send"] == []


# ------------------------------------------------------- px-2-19
def test_a_single_chunk_document_is_still_found():
    index = memory.DocumentIndex()
    index.add("d1", "نحو", "الفاعل مرفوع دايما في الجملة الفعلية.")
    out = index.answer("الفاعل")
    assert out["found"] is True


def test_a_long_unpunctuated_sentence_is_split():
    chunks = memory.chunk_text("كلمة " * 400, size=200)
    assert len(chunks) > 1
    assert all(len(chunk) <= 400 for chunk in chunks)


def test_arabic_digits_and_arabic_numbers_match():
    assert memory.normalise("١٠٠") == memory.normalise("100")
    assert "5" in memory.normalise("5 كتب")


# ------------------------------------------------------- px-3-16
def test_decimals_and_times_are_not_split():
    from kemet_ext import speech

    parts = speech.split_sentences("السعر 3.14 والميعاد 10:30.")
    assert len(parts) == 1


def test_speech_splits_the_whole_text_and_marks_the_cut_in_the_plan():
    """d14-13: مفيش قص صامت في التقسيم — القص في `plan` وبيتقال للمستخدم."""
    from kemet_ext import speech

    body = "كلام. " * 2000
    parts = speech.split_sentences(body)
    assert sum(len(p) for p in parts) > speech.MAX_SPEECH_CHARS

    plan = speech.plan(body)
    assert plan.truncated is True
    assert plan.segments[-1].text == speech.TRUNCATED_NOTE


def test_a_single_source_is_not_limited_to_two_results():
    from kemet_ext import websearch

    pages = {"query": {"search": [
        {"title": f"صفحة {i}", "snippet": "الفاعل مرفوع"} for i in range(5)
    ]}}

    def transport(_url):
        return pages

    outcome = websearch.search("الفاعل", transport,
                               sources=(websearch.SOURCES[0],), limit=5)
    assert len(outcome.results) == 5


def test_ranking_matches_arabic_hamza_forms():
    from kemet_ext import websearch

    results = [websearch.Result("إعراب الفاعل", "https://a.example/1", "", "s"),
               websearch.Result("حاجة تانية", "https://b.example/2", "", "s")]
    assert websearch.rank(results, "اعراب", limit=1)[0].title == "إعراب الفاعل"


# ------------------------------------------------------- px-1-16
def test_the_chain_stops_when_the_time_budget_is_gone():
    from kemet_ext import model_call
    from kemet_ext.providers import ProviderError

    catalog = tuple(router_mod.ProviderInfo(n, ("chat",), True, "https://x")
                    for n in ("a", "b", "c"))
    r = router_mod.Router(catalog=catalog)
    calls = []

    def transport(info, prompt):
        calls.append(info.name)
        raise ProviderError("timeout", "بطيء")

    model = model_call.build(r, transport, budget_seconds=0.0)
    with pytest.raises(model_call.ModelUnavailable):
        model("سؤال")
    assert len(calls) <= 1        # ميزانية صفر = مش بنجرّب السلسلة كلها
