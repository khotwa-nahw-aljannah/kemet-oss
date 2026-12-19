"""حارسان في سلامة الرد كانوا بيفوّتوا حالات حقيقية.

١) نسبة سالبة «-5%»: الـregex كان بياخد الأرقام بس، فالإشارة السالبة تضيع
   والنسبة تبان ٥٪ عادية. النسبة السالبة مستحيلة، والحارس موجود عشانها.
٢) فقرة متكررة بمسافة بين النسختين: الحارس كان بيلقط التكرار الملزوق بس،
   والموديل بيكرر بمسافة أو بسطر جديد في العادة.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.brain import answer_sanity

BLOCK = "الجملة دي مكررة حرفيًا في نفس الرد ومفيش داعي للتكرار"


def test_a_negative_percentage_is_impossible_and_caught():
    assert answer_sanity.percent_out_of_range("نسبة النجاح -5% من الطلاب")


def test_a_percentage_over_a_hundred_is_caught():
    assert answer_sanity.percent_out_of_range("نسبة النجاح 200% من الطلاب")


def test_an_ordinary_percentage_is_left_alone():
    assert not answer_sanity.percent_out_of_range("نسبة النجاح 75% من الطلاب")


def test_a_block_repeated_with_a_space_is_caught():
    assert answer_sanity.repeated_block(BLOCK + " " + BLOCK)


def test_a_block_repeated_with_a_newline_is_caught():
    assert answer_sanity.repeated_block(BLOCK + "\n" + BLOCK)


def test_a_block_repeated_with_no_separator_is_still_caught():
    assert answer_sanity.repeated_block(BLOCK + BLOCK)


def test_two_different_sentences_are_not_a_repeat():
    other = "وده كلام تاني خالص مالوش علاقة بالجملة اللي قبله ولا بيكررها"
    assert not answer_sanity.repeated_block(BLOCK + " " + other)


def test_a_short_phrase_twice_is_not_a_repeated_block():
    assert not answer_sanity.repeated_block("ماشي ماشي")
