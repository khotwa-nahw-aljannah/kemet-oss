"""خمس أسئلة حقيقية على المسار الحقيقي بموديل المزوّد الحقيقي.

بيتحدد بالمتغير LIVE_SUBSET (مثال "0,1"). مش جزء من المجموعة (الاسم بيبدأ بـ_).
"""
from __future__ import annotations

import json
import os
import pathlib
import time
import uuid
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import api
from app.db import get_session
from app.security import get_current_user

BANK = pathlib.Path("/downloads/kemet-eval-200-e3e43910.jsonl")


def _questions() -> list[dict]:
    rows = [json.loads(line) for line in BANK.read_text(encoding="utf-8").splitlines() if line.strip()]
    out = []
    for subject in ("رياضيات بحتة", "كيمياء", "عربي عام", "الفقه"):
        for row in rows:
            if str(row.get("subject")) == subject and str(row.get("question") or "").strip():
                out.append({"subject": subject, "question": str(row["question"]),
                            "answer": str(row.get("answer") or "")})
                break
    out.append({"subject": "صورة", "question": "اقرأ السؤال من الصورة وقولي الإجابة",
                "answer": "(صورة)"})
    return out


def _parse(text: str) -> dict:
    reply, notes, lines, sources = [], [], [], []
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
        if frame.get("sources"):
            sources = frame["sources"]
        if frame.get("source_line"):
            lines.append(str(frame["source_line"]))
        note = (frame.get("correction") or {}).get("note") if frame.get("correction") else None
        if note:
            notes.append(str(note))
    return {"reply": "".join(reply).strip(), "notes": notes,
            "source_lines": lines, "sources": sources}


def test_live_five(db_session_factory):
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

    subset = [int(part) for part in os.environ.get("LIVE_SUBSET", "0").split(",") if part.strip()]
    results = []
    for position, index in enumerate(subset):
        if position:
            # المزوّد المجاني: رد واحد كل ٤٥ ثانية لنفس الشبكة. بنفصل بين
            # الأسئلة عشان نقيس التطبيق مش الحد.
            time.sleep(50)
        item = _questions()[index]
        started = time.monotonic()
        response = client.post("/api/chat/stream", json={"message": item["question"]})
        elapsed = round(time.monotonic() - started, 1)
        parsed = _parse(response.text)
        parsed.update({"subject": item["subject"], "question": item["question"],
                       "expected": item["answer"], "status": response.status_code,
                       "seconds": elapsed})
        from app import why as _why
        parsed["why"] = _why.last(owner)
        results.append(parsed)
        print("LIVE_ONE " + json.dumps(parsed, ensure_ascii=False), flush=True)
        with open("/tmp/live5.jsonl", "a", encoding="utf-8") as handle:
            handle.write(json.dumps(parsed, ensure_ascii=False) + "\n")
    print("LIVE_RESULT " + json.dumps(results, ensure_ascii=False))
