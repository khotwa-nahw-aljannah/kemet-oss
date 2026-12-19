import json
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app import api
from app.brain.drafting import BrainService
from app.db import get_session
from app.security import get_current_user


async def test_personal_drafts_do_not_use_untrusted_model_details(db_session_factory, monkeypatch):
    owner = uuid4()
    async with db_session_factory() as session:
        await session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner})
        await session.commit()
    calls = []

    async def bad_model(*args, **kwargs):
        calls.append(True)
        return "تأخرت بسبب ظروف طارئة وأنا طالب في الثانوية الأزهرية."

    monkeypatch.setattr(api, "_plain_reply", bad_model)
    monkeypatch.setattr(BrainService, "_ask", bad_model)
    monkeypatch.setattr(BrainService, "enabled", property(lambda _: True))
    app = FastAPI()
    app.include_router(api.router)

    async def session_override():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=owner, user_id=owner)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        conversation = (await client.post("/api/app-conversations", json={"title": "QA"})).json()["id"]
        for prompt, expected in [
            ("اكتبلي رسالة اعتذار قصيرة لمدرسي لأني اتأخرت", ("تأخري", "[اسم المدرس]")),
            ("اكتب لي إيميل لشركة أقدم فيه على شغل صيفي", ("العمل الصيفي", "[اسم الشركة]")),
        ]:
            for url, body in [("/api/chat/stream", {"message": prompt}),
                              (f"/api/app-conversations/{conversation}/ask/stream", {"text": prompt})]:
                response = await client.post(url, json=body)
                items = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: {")]
                draft = "".join(frame.get("delta", "") for frame in items)
                assert response.status_code == 200
                assert all(phrase in draft for phrase in expected), draft
                assert not any(fact in draft for fact in ("طارئة", "الأزهرية", "اليوم", "أعدكم")), draft
        assert not calls
        messages = (await client.get(f"/api/app-conversations/{conversation}/messages")).json()["items"]
        assert [message["status"] for message in messages] == ["approved", "draft", "approved", "draft"]
