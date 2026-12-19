"""Reading a streamed reply: the parser keeps text and drops everything else."""

from __future__ import annotations

import json

from app.brain.client import sse_text


def line(delta: dict) -> str:
    return "data: " + json.dumps({"choices": [{"delta": delta}]}, ensure_ascii=False)


def test_a_text_piece_comes_through():
    assert sse_text(line({"content": "المبتدأ"})) == "المبتدأ"


def test_an_empty_piece_is_not_text():
    assert sse_text(line({"content": ""})) is None
    assert sse_text(line({"role": "assistant"})) is None


def test_the_end_marker_ends_the_stream():
    assert sse_text("data: [DONE]") is None


def test_keep_alive_comments_are_ignored():
    assert sse_text(": ping") is None
    assert sse_text("") is None
    assert sse_text(None) is None


def test_lines_that_are_not_events_are_ignored():
    assert sse_text("event: message") is None
    assert sse_text("data: not json") is None
    assert sse_text("data: []") is None


def test_a_trailing_space_after_data_is_fine():
    assert sse_text("data:" + json.dumps({"choices": [{"delta": {"content": "ب"}}]})) == "ب"
