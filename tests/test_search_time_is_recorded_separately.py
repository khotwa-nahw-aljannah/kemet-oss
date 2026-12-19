"""The real search is measured as search, not billed to the model.

١٩ ديسمبر ٢٠٢٦: سؤال سعر على حساب عادي خد ٢.٦ ثانية و`search_ms` كان ١.٢
مللي، لأن البحث الحقيقي بيحصل جوه `_ask` والمسار ده ماكانش بياخد turn_id.
"""

import inspect

from app import timing
from app.brain import drafting


def test_the_app_turn_hands_its_turn_id_to_ask():
    source = inspect.getsource(drafting.BrainService._answer_in_app_turn)
    assert source.count("turn_id=turn_id,") >= 2


def test_the_retry_does_not_add_model_time_twice():
    source = inspect.getsource(drafting.BrainService._no_refusal_on_ordinary_questions)
    assert 'timing.add(turn_id, "model_ms"' not in source


def test_two_search_stages_in_one_turn_add_up():
    timing.add("turn-test-1", "search_ms", 1.2)
    timing.add("turn-test-1", "search_ms", 120.0)
    assert timing._pending["turn-test-1"]["search_ms"] == 121.2
    timing._pending.pop("turn-test-1", None)


def test_ask_records_the_grounded_search_with_the_turn_id():
    source = inspect.getsource(drafting.BrainService._ask)
    assert 'timing.add(turn_id, "search_ms", timing.now_ms() - search_started)' in source
