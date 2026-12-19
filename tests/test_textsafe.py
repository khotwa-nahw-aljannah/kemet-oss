"""تنضيف النص: علامات الماركداون بتتشال، والكود مبيتلمسش."""
from __future__ import annotations

from kemet_ext import textsafe as ts


def test_bold_markers_are_removed_from_prose():
    assert ts.clean("**أهلا** بيك") == "أهلا بيك"


def test_underscore_markers_are_removed_from_prose():
    assert ts.clean("_مهم_ جدا") == "مهم جدا"


def test_code_blocks_survive_untouched():
    original = "جرّب ده:\n```python\nif a <= b and c != d:\n    print('x')\n```"
    assert ts.clean(original) == original


def test_inline_code_survives():
    original = "استخدم `a <= b` في الشرط"
    assert ts.clean(original) == original


def test_operators_are_counted_before_and_after():
    original = "**ملاحظة** الشرط `x != y` و`a <= b`"
    cleaned = ts.clean(original)
    assert ts.operators_intact(original, cleaned) is True


def test_preserves_code_reports_a_lost_block():
    original = "```\na <= b\n```"
    assert ts.preserves_code(original, "a <= b") is False
    assert ts.preserves_code(original, ts.clean(original)) is True


def test_has_code_detects_both_forms():
    assert ts.has_code("`x`") is True
    assert ts.has_code("```\nx\n```") is True
    assert ts.has_code("كلام عادي") is False


def test_headings_lose_their_hashes():
    assert "#" not in ts.clean("## عنوان\nنص")
