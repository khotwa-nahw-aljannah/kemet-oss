"""ستة أسئلة فقه على المسار الحقيقي: كل واحد يقول «من مصدر» ولا «وقف»."""
from __future__ import annotations

import json
import pathlib
import uuid
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api
from app.db import get_session
from app.security import get_current_user

QUESTIONS = [
    ("عصبات", "ما أنواع العصبات النسبية في الميراث؟"),
    ("ميراث", "كيف يُقسم ميراث رجل مات عن زوجة وابن وبنت؟"),
    ("طلاق", "ما عدة المطلقة قبل الدخول؟"),
    ("زكاة", "ما نصاب زكاة المال ومتى يجب؟"),
    ("صلاة مسافر", "كيف يصلي المسافر ومتى يقصر؟"),
    ("حج", "ما أركان الحج الأربعة؟"),
    ("صيام-مبطلات", "ما مبطلات الصيام؟"),
    ("صيام-وصال", "ما هو الوصال في الصوم؟"),
]


def _parse(text: str) -> dict:
    reply, status, sources, out_line = [], [], [], []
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
        if not isinstance(frame, dict):
            continue
        if frame.get("delta"):
            reply.append(str(frame["delta"]))
        if frame.get("status"):
            status.append(str(frame["status"]))
        if frame.get("sources"):
            sources = frame["sources"]
        if frame.get("source_line"):
            out_line.append(str(frame["source_line"]))
    return {"reply": "".join(reply).strip(), "status": status, "sources": sources,
            "source_line": " | ".join(out_line)}


def test_fiqh_six(db_session_factory):
    app = FastAPI()
    app.include_router(api.router)
    owner = uuid.uuid4()

    async def _session():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
        id=str(owner), user_id=str(owner))
    client = TestClient(app, raise_server_exceptions=False)

    # تحميل فهرس الفقه المخزّن في قاعدة بيانات الاختبار، عشان نشوف حالة
    # «جاوب من مصدر» مش بس حالة «وقف».
    import asyncio

    from app.brain import internal_docs

    async def _seed():
        total = 0
        async with db_session_factory() as session:
            total += await internal_docs.seed(session)
            # بنك الأسئلة الشرعية المُخرَّج (١٣٩١ صف) — مصدر تاني في نفس الفهرس.
            bank = pathlib.Path("data/sharia-bank-chunks.json")
            if bank.exists():
                total += await internal_docs.seed(session, bank)
        return total

    print("SEEDED " + str(asyncio.run(_seed())), flush=True)

    import os as _os

    only = _os.environ.get("FIQH_ONLY", "").strip()
    pairs = [(l, q) for l, q in QUESTIONS if not only or l == only]
    for label, question in pairs:
        response = client.post("/api/chat/stream", json={"message": question})
        parsed = _parse(response.text)
        blocked = "sharia_no_source" in parsed["status"]
        outcome = "وقف" if blocked else ("من مصدر" if parsed["sources"] else "رد بلا مصدر")
        row = {"label": label, "outcome": outcome, "reply": parsed["reply"][:600],
               "sources": parsed["sources"][:2],
               "source_line": parsed.get("source_line", "")}
        print("FIQH " + json.dumps(row, ensure_ascii=False), flush=True)
