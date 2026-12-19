# تعليق عربي: فحص المصدر فقط للتأكد أن الـ endpoint لا يعرض أي نص سؤال أو إجابة.
import inspect

from app import main
from app.brain import answer_cache


def test_the_answer_cache_health_serves_no_question_text():
    source = inspect.getsource(main.health_answer_cache)

    assert "answer_cache.stats" in source
    assert "hours" in source
    for forbidden in ("question", "answer_text", "content"):
        assert forbidden not in source


def test_the_owner_slice_is_its_own_measurement():
    # شريحة المالك هي قياسه هو، مش الترافيك الكلي
    assert "owner_stats" in inspect.getsource(main.health_answer_cache)
    assert "own_chat" in inspect.getsource(main.health_answer_cache)
    assert "owner_id = :owner" in inspect.getsource(answer_cache.owner_stats)
    assert "shadow_would_hit" in inspect.getsource(answer_cache.owner_stats)
