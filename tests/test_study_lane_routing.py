"""A study question goes to the study lane, and says so when the lane is empty."""

import inspect
from types import SimpleNamespace

from app import model_registry
from app.brain import drafting
from app.brain.study_lane import is_study_question


def test_grammar_and_subject_questions_are_study():
    for text in ("في جملة «نجح الطالبُ»، ايه إعراب كلمة الطالب؟",
                 "اجمع كلمة «كتاب» جمع تكسير",
                 "اشرحلي التفاضل",
                 "مساحة مثلث قاعدته 10 وارتفاعه 6 كام؟",
                 "ايه حكم صلاة الجماعة في الفقه؟"):
        assert is_study_question(text) is True, text


def test_chat_and_prices_are_not_study():
    for text in ("قولي نكتة", "اخبارك ايه", "سعر كتاب الفيزياء النهاردة؟",
                 "اكتبلي رسالة اعتذار", ""):
        assert is_study_question(text) is False, text


def test_the_lane_only_offers_usable_providers(monkeypatch):
    entry = SimpleNamespace(key="gemini", base_url="https://example.invalid/v1")
    monkeypatch.setattr(model_registry, "usable_entries", lambda: [entry])
    attempts = model_registry.study_attempts()
    assert attempts
    assert all(pair[0].key == "gemini" for pair in attempts)
    assert all(model_registry.may_answer_study(pair[1]) for pair in attempts)


def test_the_answer_path_uses_the_lane_and_has_an_honest_fallback():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "study = is_study_question(question)" in source
    assert "not study" in source
    assert "model_registry.study_attempts()" in source
    assert "STUDY_UNSURE_LINE" in source


def test_the_lane_has_one_short_deadline():
    source = inspect.getsource(drafting.BrainService._complete)
    assert "lane_deadline = loop.time() + 8.0" in source
