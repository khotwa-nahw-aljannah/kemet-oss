import asyncio

import pytest

from app import tool_executor


def run(name, payload):
    return asyncio.run(tool_executor.TOOLS[name].run(payload))


def test_tools_are_registered_and_read_only():
    names = {spec.name for spec in tool_executor.TOOLS.values()}
    for name in ("text.key_terms", "text.reading_time", "study.flashcards",
                 "math.percent", "text.similarity"):
        assert name in names
        assert tool_executor.TOOLS[name].read_only is True


def test_key_terms_returns_repeated_words():
    result = run("text.key_terms", {"text": "الصيام الصيام الصيام مبطلات الوضوء الوضوء"})
    assert result["terms"][0]["term"] == "الصيام"
    assert result["terms"][0]["count"] == 3


def test_reading_time_scales_with_length():
    short = run("text.reading_time", {"text": " ".join(["كلمة"] * 150)})
    long = run("text.reading_time", {"text": " ".join(["كلمة"] * 900)})
    assert short["reading_minutes"] == 1
    assert long["reading_minutes"] == 6
    assert long["studying_minutes"] > long["reading_minutes"]


def test_flashcards_splits_questions_from_answers():
    text = "ما حكم الوصال؟ الوصال حرام. ما الدليل؟ حديث إياكم والوصال."
    result = run("study.flashcards", {"text": text})
    assert result["count"] == 2
    assert result["cards"][0]["answer"].startswith("الوصال حرام")


def test_flashcards_refuses_text_without_questions():
    with pytest.raises(tool_executor.ToolError):
        run("study.flashcards", {"text": "نص عادي من غير أي سؤال خالص"})


def test_percent_is_computed_in_code():
    assert run("math.percent", {"part": 18, "whole": 20})["percent"] == 90.0
    with pytest.raises(tool_executor.ToolError):
        run("math.percent", {"part": 1, "whole": 0})


def test_similarity_normalises_hamza_and_ta_marbuta():
    high = run("text.similarity", {"first": "الوصال في الصوم حرام",
                                   "second": "الوصال فى الصوم حرام"})
    low = run("text.similarity", {"first": "الوصال في الصوم حرام",
                                  "second": "الحج واجب على المسلم"})
    assert high["similarity"] > 0.9
    assert low["similarity"] < 0.5
