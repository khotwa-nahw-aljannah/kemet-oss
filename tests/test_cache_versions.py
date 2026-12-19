"""إصدارات الكاش مربوطة بالكوميت، والتجاوز للتجارب بس.

١٧ ديسمبر ٢٠٢٦ — قرار الوالد: الافتراضي الكوميت، والتجاوز الصريح للتجربة
المحلية بس. رقم يزوّده إنسان بينسى، والكاش بيسيب إجابة قديمة.
"""

import importlib

from app.brain import versions


def test_the_default_is_the_build_commit(monkeypatch):
    monkeypatch.delenv("KEMET_PROMPT_VERSION", raising=False)
    monkeypatch.delenv("KEMET_GATE_VERSION", raising=False)
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", "abc1234")
    importlib.reload(versions)
    assert versions.prompt_version() == "abc1234"
    assert versions.gate_version() == "abc1234"


def test_an_explicit_override_is_allowed_for_local_work(monkeypatch):
    monkeypatch.setenv("KEMET_PROMPT_VERSION", "local-test")
    importlib.reload(versions)
    assert versions.prompt_version() == "local-test"
    monkeypatch.delenv("KEMET_PROMPT_VERSION", raising=False)
    importlib.reload(versions)


def test_a_row_from_another_build_is_not_current(monkeypatch):
    monkeypatch.delenv("KEMET_PROMPT_VERSION", raising=False)
    monkeypatch.delenv("KEMET_GATE_VERSION", raising=False)
    monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", "abc1234")
    importlib.reload(versions)
    assert versions.cache_row_is_current(
        {"prompt_version": "abc1234", "gate_version": "abc1234"})
    assert not versions.cache_row_is_current(
        {"prompt_version": "old", "gate_version": "abc1234"})
    assert not versions.cache_row_is_current({})
