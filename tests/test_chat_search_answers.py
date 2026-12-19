from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app import net_guard, tool_runner
from app.api import router
from app.db import get_session
from app.security import get_current_user


async def test_news_brief_gives_todays_report_before_link_and_skips_stale_items(db_session_factory, monkeypatch):
    owner = uuid4()
    async with db_session_factory() as session:
        await session.execute(text("INSERT INTO kemet_users (id) VALUES (:id)"), {"id": owner})
        await session.commit()

    async def search_list(*args, **kwargs):
        return {"message": "لقيت روابط عن مصر فقط"}

    async def fake_feed(client, url, **kwargs):
        good = (datetime.now(timezone.utc) - timedelta(seconds=1)).strftime("%a, %d %b %Y %H:%M:%S +0000")
        xml = f"""<rss><channel><item><title>مصر تفتتح مكتبة</title>
        <description>افتتحت مصر مكتبة جديدة في وسط القاهرة.</description>
        <link>https://www.bbc.com/arabic/test-story</link><pubDate>{good}</pubDate></item>
        <item><title>مصر: خبر قديم</title><description>خبر قديم.</description>
        <link>https://www.bbc.com/arabic/stale-story</link>
        <pubDate>Wed, 01 Jan 2020 08:00:00 +0000</pubDate></item></channel></rss>"""
        return SimpleNamespace(status_code=200, text=xml)

    monkeypatch.setattr(tool_runner, "run_read_tool", search_list)
    monkeypatch.setattr(net_guard, "get_public", fake_feed)
    api = FastAPI()
    api.include_router(router)

    async def session_override():
        async with db_session_factory() as session:
            yield session

    api.dependency_overrides[get_session] = session_override
    api.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=owner, user_id=owner)
    async with AsyncClient(transport=ASGITransport(app=api), base_url="http://test") as client:
        response = await client.post("/api/chat/stream", json={"message": "لخصلي آخر أخبار مصر النهاردة"})
        import json

        frames = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: {")]
        answer = "".join(frame.get("delta", "") for frame in frames)
        assert response.status_code == 200
        assert "افتتحت مصر مكتبة جديدة" in answer
        assert answer.index("افتتحت") < answer.index("https://")
        assert "https://www.bbc.com/arabic/test-story" in answer
        assert "خبر قديم" not in answer
        created = await client.post("/api/app-conversations", json={"title": "أخبار"})
        thread = created.json()["id"]
        result = await client.post(f"/api/app-conversations/{thread}/ask/stream",
                                   json={"text": "لخصلي آخر أخبار مصر النهاردة"})
        assert result.status_code == 200
        assert '"status": "search_answer"' in result.text
        messages = await client.get(f"/api/app-conversations/{thread}/messages")
        found = messages.json()["items"][-1]
        assert found["delivery_note"] == {"kind": "search_answer"}
        assert found["body"] == answer


async def test_named_topic_uses_canonical_article_and_does_not_turn_price_into_overview(monkeypatch):
    from app import tool_executor, tool_intent
    from app.brain import search_answers

    calls = []

    async def overview(payload):
        calls.append(payload["title"])
        return {"title": "إسحاق نيوتن", "url": "https://ar.wikipedia.org/wiki/Newton",
                "type": "standard", "extract": "إسحاق نيوتن عالم إنجليزي. ساهم في الفيزياء."}

    monkeypatch.setattr(tool_executor, "_wiki_summary", overview)
    prompt = "دورلي على نيوتن"
    result = await search_answers.in_app(prompt, tool_intent.detect(prompt))
    assert result and result.found
    assert result.text.startswith("إسحاق نيوتن عالم إنجليزي.")
    assert result.text.endswith("https://ar.wikipedia.org/wiki/Newton")
    price = "ابحثلي عن أسعار اللابتوب في مصر النهاردة"
    answer = await search_answers.in_app(price, tool_intent.detect(price))
    assert answer is None or not answer.found
    assert calls == ["نيوتن"]
