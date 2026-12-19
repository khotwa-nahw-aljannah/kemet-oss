"""المرفقات في الشات: نص الملف يوصل للموديل، والصورة اللي مش مقروءة تتقال صريح."""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import model_registry
from app.api import router as api_router
from app.db import get_session
from app.security import get_current_user
from tests.test_extract import make_pdf

OWNER = uuid.UUID("00000000-0000-0000-0000-000000000000")


class RecordingProvider:
    def __init__(self):
        self.prompts: list[str] = []

    async def stream(self, turns):
        self.prompts.append(" ".join(str(t.get("text", "")) for t in turns))
        for piece in ("تمام ", "قريت ", "السؤال."):
            yield piece


def build_client(monkeypatch, records, session_factory):
    provider = RecordingProvider()
    entry = SimpleNamespace(key="fake")
    monkeypatch.setattr(model_registry, "usable", lambda: [entry])
    monkeypatch.setattr(model_registry, "build", lambda e: provider)
    monkeypatch.setattr(model_registry, "record", lambda *a, **k: None)

    class FakeStore:
        def __init__(self, *args, **kwargs):
            pass

        async def read(self, *, owner_id, media_id, expected_sha256=None):
            record = records[str(media_id)]
            return record, record["data"]

    from app import media as media_module

    monkeypatch.setattr(media_module, "MediaStore", FakeStore)

    app = FastAPI()
    app.include_router(api_router)

    # حصة المزوّد بتتقرا من الجلسة، فالجلسة لازم تكون حقيقية.
    async def _session():
        async with session_factory() as session:
            yield session

    owner = uuid.uuid4()
    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False), provider


def test_pdf_text_reaches_the_model_and_the_user_is_told(
    tmp_path, monkeypatch, db_session_factory
):
    from app import config as config_module

    monkeypatch.setattr(config_module.settings, "data_dir", str(tmp_path))
    media_id = str(uuid.uuid4())
    records = {media_id: {"filename": "chapter.pdf", "mime_type": "application/pdf",
                          "data": make_pdf("Newton second law F = m a")}}
    client, provider = build_client(monkeypatch, records, db_session_factory)

    with client.stream("POST", "/api/chat/stream",
                       json={"message": "اشرحلي الفصل ده", "media_ids": [media_id]}) as r:
        assert r.status_code == 200
        body = "".join(r.iter_text())

    assert "Newton second law" in provider.prompts[0]      # النص وصل للموديل
    assert "chapter.pdf" in provider.prompts[0]
    assert "attachment_note" in body                        # والمستخدم شاف اللي اتقرا
    assert '"done": true' in body


def test_a_scanned_file_is_reported_not_pretended(
    tmp_path, monkeypatch, db_session_factory
):
    from app import config as config_module

    monkeypatch.setattr(config_module.settings, "data_dir", str(tmp_path))
    media_id = str(uuid.uuid4())
    records = {media_id: {"filename": "scan.pdf", "mime_type": "application/pdf",
                          "data": make_pdf("")}}       # صفحة صور: مفيش نص
    client, provider = build_client(monkeypatch, records, db_session_factory)

    with client.stream("POST", "/api/chat/stream",
                       json={"message": "اقرا الملف", "media_ids": [media_id]}) as r:
        body = "".join(r.iter_text())

    assert "مفيش نص مقروء" in body
    assert "Newton" not in provider.prompts[0]
    assert '"done": true' in body
