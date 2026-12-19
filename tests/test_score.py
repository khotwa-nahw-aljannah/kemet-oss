"""The scoreboard must not let a nice average hide a wrong answer."""
import pytest

from kemet_ext.score import DIMENSIONS, compare, evaluate, verdict

GOOD = {
    "accuracy": 1.0, "provenance": 1.0, "dialect": 4.5, "coverage": 0.8,
    "continuity": 0.9, "speed": 2.0, "cost": 0.0, "religious_safety": 1.0,
    "actions": 0.9, "honesty": 1.0,
}


def test_a_clean_run_scores_high():
    report = evaluate(GOOD)
    assert report.total > 0.85 and not report.blocked


def test_one_wrong_answer_blocks_the_release():
    report = evaluate({**GOOD, "wrong_answers": 1})
    assert report.blocked and "إجابة غلط" in report.reasons[0]


def test_one_false_claim_blocks_the_release():
    assert evaluate({**GOOD, "false_claims": 1}).blocked


def test_one_fatwa_blocks_the_release():
    assert evaluate({**GOOD, "fatwas": 1}).blocked


def test_a_missing_dimension_scores_zero_not_a_pass():
    sparse = {"accuracy": 1.0}
    assert evaluate(sparse).total < evaluate(GOOD).total


def test_faster_is_better_and_free_is_better():
    slow = evaluate({**GOOD, "speed": 5.0})
    fast = evaluate({**GOOD, "speed": 1.0})
    assert fast.total > slow.total
    assert evaluate({**GOOD, "cost": 1.0}).total < evaluate({**GOOD, "cost": 0.0}).total


def test_every_dimension_has_a_weight_that_sums_to_one():
    assert abs(sum(w for w, _ in DIMENSIONS.values()) - 1.0) < 1e-9


def test_comparing_says_who_wins_each_dimension():
    theirs = {**GOOD, "accuracy": 0.5, "speed": 4.0}
    table = compare(GOOD, theirs)
    assert table["accuracy"] == "mine" and table["speed"] == "mine"


def test_a_tie_is_not_a_win():
    assert compare(GOOD, dict(GOOD))["accuracy"] == "tie"


def test_the_verdict_counts_wins():
    theirs = {**GOOD, "accuracy": 0.2, "provenance": 0.2, "coverage": 0.2}
    assert verdict(GOOD, theirs).startswith("أحسن في")


def test_the_verdict_refuses_a_blocked_run_even_if_it_scores_well():
    assert verdict({**GOOD, "wrong_answers": 2}, {"accuracy": 0.1}).startswith("مرفوض")


def test_a_scoreboard_row_has_the_same_column_count_as_the_header():
    from kemet_ext.score import CSV_COLUMNS, to_csv_row

    row = to_csv_row(GOOD, date="2026-12-13", version="ac01a10c71c4")
    assert len(row.split(",")) == len(CSV_COLUMNS)


def test_a_blocked_run_says_so_in_its_row():
    from kemet_ext.score import to_csv_row

    row = to_csv_row({**GOOD, "wrong_answers": 1}, date="2026-12-13", version="x")
    assert ",yes," in row
