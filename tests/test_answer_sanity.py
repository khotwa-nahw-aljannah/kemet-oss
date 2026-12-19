"""سلامة الحساب والوحدات."""
from __future__ import annotations

from app.brain import answer_sanity as s


def test_a_wrong_sum_is_caught_and_a_right_one_passes():
    assert s.wrong_sum("2 + 3 = 6") == ["2+3=6"]
    assert s.wrong_sum("2 + 3 = 5") == []


def test_a_percentage_above_100_is_caught():
    assert s.percent_out_of_range("النسبة 140%") == ["140"]
    assert s.percent_out_of_range("النسبة 40%") == []


def test_two_units_without_a_conversion_are_flagged():
    assert s.mixed_units("الطول 3 متر و 20 سم")
    assert s.mixed_units("3 متر = 300 سم") == []


def test_a_repeated_block_is_caught():
    block = "الوصال مكروه عند الشافعية لأنه يضر بالبدن ويقطع عن العبادة"
    assert s.repeated_block(block + block) is True
    assert s.repeated_block("الوصال مكروه") is False


def test_an_answer_without_words_is_empty():
    assert s.empty_answer("...؟") is True
    assert s.empty_answer("الوصال مكروه") is False


def test_notes_collect_every_problem_once():
    kinds = [note["kind"] for note in s.notes("2 + 3 = 6 والنسبة 140%")]
    assert "sum" in kinds and "percent" in kinds
