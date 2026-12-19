"""«سعر الدولار النهارده» برقم من يومين: مايتقالش عليه النهارده.

١٧ ديسمبر ٢٠٢٦ — H138 من قياس الهاندأوفر. النص اللي وصل للطالب فعلًا هو اللي
تحت، ومكتوب فيه «اليوم الثلاثاء 15-12-2026» والنهارده ١٧.
"""
from __future__ import annotations

import json
import uuid
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api, model_registry
from app.brain import live_data_guard, rag_chat
from app.db import get_session
from app.security import get_current_user

QUESTION = "إيه سعر الدولار النهارده؟"
SHIPPED = ("لقيت 5 نتيجة عن «إيه سعر الدولار النهارده» من أخبار RSS:\n"
           "رسميًا.. سعر الدولار اليوم الثلاثاء 15-12-2026 مقابل الجنيه المصري "
           "داخل البنوك - المصري اليوم — https://news.google.com/rss/articles/x")


@pytest.fixture()
def client(db_session_factory):
    app = FastAPI()
    app.include_router(api.router)
    owner = uuid.uuid4()

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    return TestClient(app, raise_server_exceptions=False)


def _reply(text: str) -> str:
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if not payload or payload == "[DONE]":
            continue
        try:
            frame = json.loads(payload)
        except json.JSONDecodeError:
            continue
        if isinstance(frame, dict):
            out.append(str(frame.get("delta") or ""))
    return "".join(out)


def _fake_model(answer: str):
    class Provider:
        model = "fake"

        async def stream(self, *_args, **_kwargs):
            yield answer

    return Provider()


def test_a_two_day_old_dollar_price_is_not_presented_as_today(client, monkeypatch):
    async def _retrieve(_session, _question, k=3):
        return []

    monkeypatch.setattr(rag_chat, "retrieve", _retrieve)
    monkeypatch.setattr(model_registry, "build", lambda entry: _fake_model(SHIPPED))

    response = client.post("/api/chat/stream", json={"message": QUESTION})
    reply = _reply(response.text)
    assert "سعر الدولار اليوم" not in reply, reply
    assert "15-12-2026" in reply or "15-12-2026" in reply, reply
    assert "مش سعر دلوقتي" in reply or "مش رقم النهارده" in reply, reply


def test_an_undated_price_from_the_endpoint_is_refused(client, monkeypatch):
    """المسار من غير الأداة: الموديل هو اللي بيقول الرقم، ومفيش تاريخ خالص."""
    from app import tool_intent

    async def _no_tool(_text):
        return None

    monkeypatch.setattr(tool_intent, "handle", _no_tool)

    async def _retrieve(_session, _question, k=3):
        return []

    monkeypatch.setattr(rag_chat, "retrieve", _retrieve)
    monkeypatch.setattr(model_registry, "build",
                        lambda entry: _fake_model("سعر الدولار النهارده حوالي 48.5 جنيه."))

    response = client.post("/api/chat/stream", json={"message": QUESTION})
    reply = _reply(response.text)
    # الرقم من غير تاريخ مايوصلش، أياً كان السطر اللي بيقوله: الحارس بتاع
    # «السعر بيتغيّر» بيقفل المسار ده قبل الحارس بتاعنا، والاتنين بيمنعوا
    # نفس الحاجة. المهم إن ٤٨.٥ مش بتوصل، مش إن الجملة دي بالذات.
    assert "48.5" not in reply, reply
    assert "مش" in reply, reply


def test_a_price_dated_today_passes_unchanged():
    today = date(2026, 12, 17)
    reply = "سعر الدولار النهارده 48.5 جنيه (المصري اليوم · 17-12-2026)."
    assert live_data_guard.revise("إيه سعر الدولار النهارده؟", reply, today) == reply


def test_an_undated_live_number_is_refused_too():
    """قرار الوالد ١٧ ديسمبر ٢٠٢٦: رقم النهارده من غير تاريخه مايتقالش.

    الأول كان «مفيش تاريخ = مفيش حكم»، وده كان بيسيب «سعر الدولار حوالي ٤٨.٥»
    يعدّي وهو ادعاء عن النهارده بلا دليل.
    """
    reply = "سعر الدولار النهارده حوالي 48.5 جنيه."
    out = live_data_guard.revise("إيه سعر الدولار النهارده؟", reply, date(2026, 12, 17))
    assert out == live_data_guard.UNDATED
    assert "48.5" not in out


def test_an_ordinary_number_question_is_untouched():
    """القاعدة دي لأسئلة الأرقام اللي بتتغيّر، مش للحساب."""
    reply = "واحد + واحد = ٢."
    assert live_data_guard.revise("كام واحد + واحد؟", reply, date(2026, 12, 17)) == reply
    reply2 = "معركة حنين كانت سنة ٨ هجرية."
    assert live_data_guard.revise("امتى كانت معركة حنين؟", reply2,
                                  date(2026, 12, 17)) == reply2
