"""اختبارات التجميع: من البيئة لمسار جاهز، وإيه اللي ناقص بصراحة."""
from __future__ import annotations

import io
import json

import pytest

from kemet_ext import assemble, channel


def _env(**kw):
    base = {"KEMET_MODEL_URL": "https://model.example/v1", "KEMET_MODEL_TOKEN": "tok"}
    base.update(kw)
    return base


def _opener(payload):
    def opener(_request, timeout=None):
        return io.BytesIO(json.dumps(payload).encode("utf-8"))

    return opener


def _msg(text, update="u-1", channel_id="555555"):
    return channel.Inbound("telegram", channel_id, update, text)


def test_private_bot_without_allowlist_is_refused():
    with pytest.raises(ValueError):
        assemble.build({})


def test_fast_path_works_with_no_model_at_all():
    rt = assemble.build({}, open_bot=True)
    out = rt.handle(_msg("12 + 30 * 2"))
    assert out.sendable and out.capability == "math"


def test_missing_model_is_listed_not_hidden():
    rt = assemble.build({}, open_bot=True)
    assert any("موديل" in item for item in rt.missing)
    out = rt.handle(_msg("إيه رأيك في القاهرة"))
    assert "مش هخمّن" in out.text


def test_model_from_env_answers_through_the_pipeline():
    rt = assemble.build(_env(), open_bot=True, opener=_opener({"response": "القاهرة كبيرة"}))
    out = rt.handle(_msg("إيه رأيك في القاهرة"))
    assert out.source == "model" and "القاهرة كبيرة" in out.text
    assert not any("موديل" in item for item in rt.missing)


def test_injected_transport_wins_over_env():
    rt = assemble.build({}, open_bot=True, transport=lambda info, prompt: "من النقل")
    assert rt.model is not None
    assert rt.handle(_msg("إيه رأيك في القاهرة")).source == "model"


def test_tasks_db_path_is_used_when_given(tmp_path):
    db = tmp_path / "tasks.sqlite"
    rt = assemble.build({"KEMET_TASKS_DB": str(db)}, open_bot=True)
    assert rt.handle(_msg("اعمل مهمة مراجعة النحو بكرة")).sendable
    assert db.exists()
    # اللي الاختبار بيهتم بيه: المسار اتمسك، فمفيش تحذير «مفيش KEMET_TASKS_DB».
    # تحذير إن المخزن مش مشفّر (من غير KEMET_DATA_KEY) سلوك صح ومسموح هنا.
    assert not any("مفيش KEMET_TASKS_DB" in item for item in rt.missing)


def test_missing_tasks_db_is_flagged():
    rt = assemble.build({}, open_bot=True)
    assert any("مهام" in item for item in rt.missing)


def test_allowlist_is_enforced_end_to_end():
    rt = assemble.build(_env(), allowed_ids=("person-x",), opener=_opener({"response": "أهلا"}))
    assert rt.handle(_msg("إيه رأيك")).dropped == "not_allowed"
