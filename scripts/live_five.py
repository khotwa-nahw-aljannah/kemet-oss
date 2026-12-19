"""خمس أسئلة حقيقية على المسار الحقيقي بموديل المزوّد الحقيقي (openai-fast).

مفيش mock للموديل ولا للفحوصات: نفس /api/chat/stream اللي بيشتغل لايف.
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from app import api, model_registry, tool_intent  # noqa: E402
from app.db import get_session  # noqa: E402
from app.security import get_current_user  # noqa: E402

BANK = pathlib.Path("/downloads/kemet-eval-200-e3e43910.jsonl")
PICK = {"رياضيات بحتة": 0, "كيمياء": 0, "عربي عام": 0, "الفقه": 0}


def questions() -> list[dict]:
    rows = [json.loads(line) for line in BANK.read_text(encoding="utf-8").splitlines() if line.strip()]
    picked = []
    for subject, _ in PICK.items():
        for row in rows:
            if str(row.get("subject")) == subject and str(row.get("question") or "").strip():
                picked.append({"subject": subject,
                               "question": str(row["question"]),
                               "answer": str(row.get("answer") or ""),
                               "bank": str(row.get("bank_name") or "")})
                break
    picked.append({"subject": "صورة", "question": "اقرأ السؤال من الصورة وقولي الإجابة",
                   "answer": "(صورة — مسار الرؤية)", "bank": ""})
    return picked


def build_client(db_session_factory):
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


def parse_sse(text: str) -> dict:
    reply, sources, notes, lines = [], [], [], []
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
            if frame.get("delta"):
                reply.append(str(frame["delta"]))
            if frame.get("sources"):
                sources = frame["sources"]
            if frame.get("source_line"):
                lines.append(str(frame["source_line"]))
            if frame.get("correction"):
                note = frame["correction"].get("note")
                if note:
                    notes.append(str(note))
    return {"reply": "".join(reply).strip(), "sources": sources,
            "source_lines": lines, "notes": notes}


def main() -> int:
    from tests.conftest import db_session_factory  # noqa: F401 — fixture مش متاح هنا
    return 0


if __name__ == "__main__":
    print("استخدم scripts/live_five_run.py (بياخد الـsession factory من conftest)")
