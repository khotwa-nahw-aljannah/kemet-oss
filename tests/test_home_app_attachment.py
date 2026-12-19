from types import SimpleNamespace
from uuid import uuid4

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app import api, media_api
from app.config import settings
from app.db import get_session
from app.security import get_current_user


async def test_home_chat_passes_only_own_uploaded_files_to_the_reader(db_session_factory, tmp_path, monkeypatch):
    owner, stranger = uuid4(), uuid4()
    async with db_session_factory() as session:
        for uid in (owner, stranger):
            await session.execute(text('INSERT INTO kemet_users (id) VALUES (:id)'), {'id': uid})
        await session.commit()
    monkeypatch.setattr(settings, 'data_dir', str(tmp_path))
    calls = []

    async def read_with_attachment(payload, session, user):
        ids = payload['media_ids']
        extracted, _ = await api._attachment_context(session, user.id, ids)
        calls.append(ids)
        assert 'زرزور-741' in extracted
        assert 'لا تشارك هذا الملف' not in extracted
        frames = iter(['data: {"delta":"زرزور-741"}\n\n',
                       'data: {"done":true,"status":"done"}\n\n', 'data: [DONE]\n\n'])
        return StreamingResponse(frames, media_type='text/event-stream')

    monkeypatch.setattr(api, 'chat_stream', read_with_attachment)
    monkeypatch.setattr(api.BrainService, "enabled", property(lambda _: False))
    app = FastAPI()
    app.include_router(api.router)
    app.include_router(media_api.router)

    async def session_override():
        async with db_session_factory() as session:
            yield session

    current = SimpleNamespace(id=owner, user_id=owner)
    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[get_current_user] = lambda: current
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
        thread = (await client.post('/api/app-conversations', json={'title': 'QA'})).json()['id']
        async def upload(content):
            response = await client.post('/api/media', data={'kind': 'document'},
                                         files={'file': ('qa.txt', content.encode(), 'text/plain')})
            assert response.status_code == 201, response.text
            return response.json()['id']
        own_file = await upload('رقم التحقق: زرزور-741')
        current.id = current.user_id = stranger
        other_file = await upload('لا تشارك هذا الملف')
        current.id = current.user_id = owner
        denied = await client.post(f'/api/app-conversations/{thread}/ask/stream',
                                   json={'text': 'ما رقم التحقق؟', 'media_ids': [other_file]})
        assert denied.status_code == 404
        turn = await client.post(f'/api/app-conversations/{thread}/ask/stream',
                                 json={'text': 'ما رقم التحقق؟', 'media_ids': [own_file]})
        assert turn.status_code == 200 and 'زرزور-741' in turn.text
        assert calls == [[own_file]]
        rows = (await client.get(f'/api/app-conversations/{thread}/messages')).json()['items']
        assert rows[-1]['body'] == 'زرزور-741'
        assert rows[-1]['status'] == 'draft'


async def test_exact_pdf_field_is_returned_from_the_real_home_chat_route(db_session_factory, tmp_path, monkeypatch):
    from tests.test_extract import make_pdf

    owner = uuid4()
    async with db_session_factory() as session:
        await session.execute(text('INSERT INTO kemet_users (id) VALUES (:id)'), {'id': owner})
        await session.commit()
    monkeypatch.setattr(settings, 'data_dir', str(tmp_path))
    app = FastAPI()
    app.include_router(api.router)
    app.include_router(media_api.router)

    async def session_override():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=owner, user_id=owner)
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
        thread = (await client.post('/api/app-conversations', json={'title': 'QA'})).json()['id']
        response = await client.post('/api/media', data={'kind': 'document'}, files={
            'file': ('qa.pdf', make_pdf('Shelf verification code: MINT-742'), 'application/pdf'),
        })
        assert response.status_code == 201
        turn = await client.post(f'/api/app-conversations/{thread}/ask/stream', json={
            'text': 'اكتب رمز Shelf verification code الموجود في المرفق فقط.',
            'media_ids': [response.json()['id']],
        })
        assert turn.status_code == 200 and 'MINT-742' in turn.text
        rows = (await client.get(f'/api/app-conversations/{thread}/messages')).json()['items']
        assert rows[-1]['status'] == 'draft'
        assert rows[-1]['body'] == 'MINT-742'
        assert rows[-1]['delivery_note']['reader_status'] == 'document_field'


def test_conflicting_file_fields_do_not_answer_the_wrong_document():
    from app.brain.document_fields import answer

    prompt = 'اكتب Shelf verification code الموجود في المرفق'
    assert answer(prompt, 'Shelf verification code: ONE\nShelf verification code: TWO') is None
