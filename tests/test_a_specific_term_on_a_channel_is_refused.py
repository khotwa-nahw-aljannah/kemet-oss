"""حارس المصطلح لازم يشتغل على القنوات كمان، مش على «اسأل كيميت» بس.

١٩ ديسمبر ٢٠٢٦ — الحارس اتحط في `/api/chat/stream` الأول. أحمد بيكلم كيميت على
واتساب وتيليجرام وشات التطبيق، والمسار المشترك بينهم هو الـcomposer في
`drafting`، فالحارس لازم يقف هناك كمان قبل ما الرد يتسلّم.
"""

import inspect

from app.brain import drafting


def _composer_source() -> str:
    for name in dir(drafting.BrainService):
        if not name.startswith("_"):
            continue
        try:
            source = inspect.getsource(getattr(drafting.BrainService, name))
        except (OSError, TypeError):
            continue
        if "attach_general_note(" in source and "clean_reply(reply)" in source:
            return source
    raise AssertionError("the reply composer was not found")


def test_the_shared_composer_checks_the_term_guard():
    source = _composer_source()
    assert "honest_line_for(" in source


def test_the_guard_runs_before_the_reply_is_finalised():
    source = _composer_source()
    assert source.index("honest_line_for(") < source.index("attach_general_note(\n")


def test_a_turn_that_found_results_is_left_alone():
    """لو فيه نتيجة بحث، الرد له مصدر — الحارس مالوش دعوة."""
    source = _composer_source()
    block = source[source.index("if not results:"):source.index("honest_line_for(")]
    assert "if not results:" in block
