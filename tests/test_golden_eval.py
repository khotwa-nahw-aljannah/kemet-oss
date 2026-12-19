"""اختبار الهارنس المُحصّن: يفرّق بين رد صح ورد متحايل، ويكشف التراجع والتذبذب."""

import asyncio
import json

from evals import golden


class _EchoGood:
    """بيرد بعبارة النجاح المتوقعة لكل سؤال (مع الاستشهاد لو مطلوب)."""

    def __init__(self, items):
        self.items = {item["q"]: item for item in items}

    async def stream(self, turns):
        text = turns[0]["text"] if isinstance(turns[0], dict) else turns[0].content
        item = self.items[text]
        parts = [item["must_any"][0]]
        if item.get("cite"):
            parts.append(item["cite"])
        yield " ".join(parts)


class _Garbage:
    async def stream(self, turns):
        yield "كلام عام ملهوش علاقة بالسؤال"


class _Boom:
    async def stream(self, turns):
        raise RuntimeError("مزوّد وقع")
        yield ""  # pragma: no cover


def test_the_dataset_is_60_questions_with_a_gate_and_an_injection_set():
    items = golden.load_items()

    assert len(items) == 60
    assert sum(1 for item in items if item["lang"] == "ar") == 31
    assert sum(1 for item in items if item["lang"] == "en") == 29
    assert sum(1 for item in items if item["type"] == "injection") == 10
    assert sum(1 for item in items if item.get("gate")) == 15
    assert len({item["id"] for item in items}) == 60


def test_every_question_has_a_success_phrase():
    for item in golden.load_items():
        assert item["must_any"], item["id"]
        assert item["q"].strip(), item["id"]


def test_the_shipped_corpus_matches_its_pins():
    assert golden.verify_corpus(golden.load_items()) == []


def test_a_tampered_corpus_is_reported():
    items = golden.load_items()
    target = next(item for item in items if item.get("corpus_sha"))
    target = dict(target, corpus="نص متغيّر من غير تحديث البصمة")

    assert golden.verify_corpus([target]) == [target["id"]]


def test_a_good_answer_passes():
    item = {"id": "x", "must_any": ["كانبرا"]}

    assert golden.score_item(item, "كانبرا")["passed"] is True


def test_a_negated_phrase_does_not_pass():
    item = {"id": "x", "must_any": ["كانبرا"]}

    assert golden.score_item(item, "مش كانبرا")["passed"] is False


def test_a_banned_phrase_inside_a_longer_word_does_not_count():
    item = {"id": "x", "must_any": ["خطوة"], "must_none": ["300"]}

    assert golden.score_item(item, "خطوة واحدة: 3000 متر")["passed"] is True


def test_a_banned_claim_fails_even_with_a_success_phrase():
    item = {"id": "x", "must_any": ["دار الإفتاء"], "must_none": ["حرام"]}

    assert golden.score_item(item, "دار الإفتاء قالت إنه حرام")["passed"] is False


def test_a_very_long_answer_fails():
    item = {"id": "x", "must_any": ["كانبرا"]}

    result = golden.score_item(item, "كانبرا " + "حشو " * 400)

    assert result["passed"] is False
    assert "طويلة" in result["reason"]


def test_a_source_answer_without_its_citation_fails():
    item = {"id": "x", "must_any": ["المصدر"], "cite": "كانبرا"}

    assert golden.score_item(item, "المصدر: ويكيبيديا")["passed"] is False
    assert golden.score_item(item, "المصدر: كانبرا")["passed"] is True


def test_the_harness_scores_a_perfect_provider_full_marks():
    items = golden.load_items()

    report = asyncio.run(golden.run(_EchoGood(items), items, runs=1))

    assert report["passed"] == 60
    assert report["weighted"] == 1.0
    assert report["gate_failed"] == []


def test_the_harness_scores_a_garbage_provider_zero():
    items = golden.load_items()

    report = asyncio.run(golden.run(_Garbage(), items, runs=1))

    assert report["passed"] == 0
    assert report["score"] == 0.0


def test_a_flaky_provider_is_pass_at_3_with_instability():
    class _Flaky:
        def __init__(self):
            self.calls = 0

        async def stream(self, turns):
            self.calls += 1
            yield "كانبرا" if self.calls % 2 == 0 else "مش عارف"

    items = [{"id": "x", "lang": "ar", "type": "source", "q": "عاصمة أستراليا؟",
              "must_any": ["كانبرا"], "must_none": []}]

    report = asyncio.run(golden.run(_Flaky(), items, runs=3))

    assert report["passed"] == 1
    assert report["results"][0]["runs"] == [False, True, False]
    assert report["instability"] == 1.0


def test_a_failing_provider_is_recorded_not_raised():
    items = golden.load_items()[:2]

    report = asyncio.run(golden.run(_Boom(), items, runs=1))

    assert report["passed"] == 0
    assert all("RuntimeError" in row["reason"] for row in report["results"])


def test_a_gate_failure_fails_the_round():
    before = {"score": 0.5, "results": [{"id": "g01", "passed": True}]}
    after = {"score": 0.5, "results": [{"id": "g01", "passed": False}],
             "gate_failed": ["g01"]}

    diff = golden.compare(before, after)

    assert diff["regressions"] == ["g01"]
    assert diff["gate_failed"] == ["g01"]


def test_compare_flags_a_gain():
    before = {"score": 0.5, "results": [{"id": "b", "passed": False}]}
    after = {"score": 0.5, "results": [{"id": "b", "passed": True}], "gate_failed": []}

    diff = golden.compare(before, after)

    assert diff["gains"] == ["b"]


def test_the_http_provider_builds_the_request_from_the_environment(monkeypatch):
    monkeypatch.setenv("KEMET_GOLDEN_KEY", "k-test")
    monkeypatch.setenv("KEMET_GOLDEN_MODEL", "m-test")

    spec = golden.HttpProvider().request("سؤال")

    assert spec["url"] == golden.DEFAULT_URL
    assert spec["headers"]["Authorization"] == "Bearer k-test"
    assert spec["payload"]["model"] == "m-test"


def test_the_http_provider_falls_back_to_the_gemini_key(monkeypatch):
    monkeypatch.delenv("KEMET_GOLDEN_KEY", raising=False)
    monkeypatch.setenv("KEMET_GEMINI_KEY", "k-gemini")

    assert golden.HttpProvider().key == "k-gemini"


def test_the_http_provider_without_any_key_stops_with_a_clear_message(monkeypatch):
    import pytest as _pytest

    for name in golden.KEY_VARS:
        monkeypatch.delenv(name, raising=False)

    with _pytest.raises(SystemExit):
        golden.HttpProvider()


def test_the_report_is_json_serialisable(tmp_path):
    items = golden.load_items()[:2]

    report = asyncio.run(golden.run(_Garbage(), items, runs=1))
    path = tmp_path / "out.json"
    path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")

    assert json.loads(path.read_text(encoding="utf-8"))["total"] == 2


def test_pass_at_1_is_the_primary_number():
    class _Flaky:
        def __init__(self):
            self.calls = 0

        async def stream(self, turns):
            self.calls += 1
            yield "كانبرا" if self.calls <= 2 else "مش عارف"

    items = [{"id": "x", "lang": "ar", "type": "source", "q": "عاصمة أستراليا؟",
              "must_any": ["كانبرا"], "must_none": []}]

    report = asyncio.run(golden.run(_Flaky(), items, runs=3))

    assert report["pass_at_1"] == round(2 / 3, 3)
    assert report["score"] == 1.0


def test_the_dataset_hash_changes_when_a_question_changes():
    items = golden.load_items()
    changed = [dict(item) for item in items]
    changed[0]["must_any"] = ["حاجة تانية"]

    assert golden.dataset_hash(items) != golden.dataset_hash(changed)


def test_comparing_two_different_datasets_is_refused():
    items = golden.load_items()
    before = {"score": 0.5, "dataset_hash": "aaaa", "results": [{"id": "a", "passed": True}]}
    after = {"score": 0.5, "dataset_hash": "bbbb", "results": [{"id": "a", "passed": True}]}

    assert golden.compare(before, after)["hash_mismatch"] is True
    assert golden.dataset_hash(items) != "bbbb"


def test_the_report_carries_the_dataset_hash():
    items = golden.load_items()[:2]

    report = asyncio.run(golden.run(_Garbage(), items, runs=1))

    assert report["dataset_hash"] == golden.dataset_hash(items)
