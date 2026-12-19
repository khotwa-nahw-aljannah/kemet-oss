"""A turn that ran no search never says «دورت وملقيتش مصدر».

١٩ ديسمبر ٢٠٢٦: «اعملي تطبيق آلة حاسبة» في شات التطبيق ردّ «دورت وملقيتش
مصدر واضح للسؤال ده» — والباحث مااتنداش، وneeds_search بيرجّع False للسؤال ده.
"""

import inspect

from app.brain import drafting, grounding, prompts


def test_the_line_exists_and_claims_no_search():
    line = grounding.NO_SEARCH_ASK_MORE
    assert "دورت" not in line
    assert "مصدر" not in line
    assert "عايز تعمله" in line


def test_the_turn_replaces_the_stall_line_when_no_search_ran():
    source = inspect.getsource(drafting.BrainService._ask)
    assert 'str((search or {}).get("status") or "") == "skipped"' in source
    assert "reply = grounding.NO_SEARCH_ASK_MORE" in source


def test_a_search_turn_keeps_the_stall_line_available():
    """الاستبدال مشعام: التيرن اللي فيه بحث لسه بيقدر يقول السطر."""
    source = inspect.getsource(drafting.BrainService._ask)
    assert "HONEST_UNCERTAIN" in source
    assert "not number_question" in source
