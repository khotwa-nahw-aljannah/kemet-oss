from app import tool_intent, web_search
from app.brain import search_answers


async def test_verified_publisher_price_has_the_exact_source_and_a_check_date(monkeypatch):
    async def read(url, **kwargs):
        assert kwargs['visible_only'] is True
        assert url == 'https://www.netflix.com/eg/'
        return ['بسعر يبدأ من 110 ج.م.']

    monkeypatch.setattr(web_search, 'read_official_prices', read)
    prompt = 'سعر اشتراك نتفليكس في مصر النهاردة؟'
    result = await search_answers.in_app(prompt, tool_intent.detect(prompt))
    assert result is not None and result.found
    assert '110 ج.م.' in result.text
    assert 'اتراجعت الصفحة' in result.text
    assert result.text.endswith('https://www.netflix.com/eg/')


async def test_conflicting_official_prices_are_not_given(monkeypatch):
    async def read(url, **kwargs):
        return ['بسعر يبدأ من 110 ج.م.', 'بسعر يبدأ من 170 ج.م.']

    monkeypatch.setattr(web_search, 'read_official_prices', read)
    prompt = 'سعر اشتراك نتفليكس في مصر النهاردة؟'
    result = await search_answers.in_app(prompt, tool_intent.detect(prompt))
    assert result is not None and not result.found
    assert '110' not in result.text and '170' not in result.text


async def test_a_laptop_without_a_model_gets_a_helpful_question_not_a_price():
    prompt = 'ابحثلي عن أسعار اللابتوب في مصر النهاردة'
    result = await search_answers.in_app(prompt, tool_intent.detect(prompt))
    assert result is not None and not result.found
    assert 'موديل' in result.text and 'ميزانية' in result.text


async def test_price_stays_sourced_in_the_user_facing_stream(db_session_factory, monkeypatch):
    import json
    from types import SimpleNamespace
    from uuid import uuid4

    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import text

    from app.api import router
    from app.db import get_session
    from app.security import get_current_user

    async def read(url, **kwargs):
        return ['بسعر يبدأ من 110 ج.م.']

    monkeypatch.setattr(web_search, 'read_official_prices', read)
    owner = uuid4()
    async with db_session_factory() as session:
        await session.execute(text('INSERT INTO kemet_users (id) VALUES (:id)'), {'id': owner})
        await session.commit()
    app = FastAPI()
    app.include_router(router)

    async def session_override():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=owner, user_id=owner)
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
        turn = await client.post('/api/chat/stream', json={'message': 'سعر اشتراك نتفليكس في مصر النهاردة؟'})
        frames = [json.loads(line[6:]) for line in turn.text.splitlines() if line.startswith('data: {')]
        assert frames[-1]['status'] == 'search_answer'
        answer = ''.join(frame.get('delta', '') for frame in frames)
        assert '110ج.م.' in answer.replace(' ', '') and 'https://www.netflix.com/eg/' in answer
