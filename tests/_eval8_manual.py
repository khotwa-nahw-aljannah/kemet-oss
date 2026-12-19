"""الثمانية المثبّتة (eval/q8.json) على المسار الحقيقي — رد + سطر مصدر بالحرف."""
from __future__ import annotations

import json
import os
import pathlib
import uuid
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api
from app.db import get_session
from app.security import get_current_user

QUESTIONS = json.loads(pathlib.Path("eval/q8.json").read_text(encoding="utf-8"))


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


def test_eval8(db_session_factory):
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

    import asyncio

    from app.brain import internal_docs

    async def _seed():
        total = 0
        async with db_session_factory() as session:
            total += await internal_docs.seed(session)
            bank = pathlib.Path("data/sharia-bank-chunks.json")
            if bank.exists():
                total += await internal_docs.seed(session, bank)
        return total

    if os.environ.get("EVAL_SEED", "1") == "1":
        print("SEEDED " + str(asyncio.run(_seed())), flush=True)

    only = [x for x in os.environ.get("EVAL_IDS", "").split(",") if x.strip()]
    for item in QUESTIONS:
        if only and item["id"] not in only:
            continue
        response = client.post("/api/chat/stream", json={"message": item["q"]})
        parsed = _parse(response.text)
        blocked = "sharia_no_source" in parsed["status"]
        outcome = "وقف" if blocked else ("من مصدر" if parsed["sources"] else "رد بلا مصدر")
        row = {"id": item["id"], "subject": item["subject"], "q": item["q"],
               "outcome": outcome, "reply": parsed["reply"][:700],
               "source_line": parsed.get("source_line", ""),
               "status": parsed["status"]}
        print("EVAL " + json.dumps(row, ensure_ascii=False), flush=True)
