import io
import shutil

import pytest
from PIL import Image, ImageDraw, ImageFont

from app import pdf_ocr
from app.brain import document_fields


def fixture_page():
    page = Image.new('RGB', (1600, 900), 'white')
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 62)
    ImageDraw.Draw(page).text((110, 260), 'Shelf verification code: AMBER-538', font=font, fill='black')
    return page


async def test_real_scanned_pdf_uses_local_ocr_when_no_vision_provider(monkeypatch):
    if not shutil.which('tesseract'):
        pytest.skip('takes the actual OCR binary')
    from app import vision

    monkeypatch.setattr(vision, 'available_entry', lambda: None)
    buf = io.BytesIO()
    fixture_page().save(buf, format='PDF')
    scanned = await pdf_ocr.read_scanned_pdf(buf.getvalue())
    assert scanned.pages_read == 1 and not scanned.unavailable
    assert document_fields.answer('اكتب Shelf verification code الموجود في المرفق', scanned.text) == 'AMBER-538'


async def test_home_chat_reads_a_photo_field_locally_and_persists_the_exact_code(db_session_factory, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4

    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    from sqlalchemy import text

    from app import api, media_api, vision
    from app.config import settings
    from app.db import get_session
    from app.security import get_current_user

    if not shutil.which('tesseract'):
        pytest.skip('takes the actual OCR binary')
    owner = uuid4()
    async with db_session_factory() as session:
        await session.execute(text('INSERT INTO kemet_users (id) VALUES (:id)'), {'id': owner})
        await session.commit()
    monkeypatch.setattr(settings, 'data_dir', str(tmp_path))
    monkeypatch.setattr(vision, 'available_entry', lambda: None)
    app = FastAPI()
    app.include_router(api.router)
    app.include_router(media_api.router)

    async def session_override():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=owner, user_id=owner)
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
        thread = (await client.post('/api/app-conversations', json={'title':'QA'})).json()['id']
        for fmt, kind, mime in [('PDF','document','application/pdf'), ('PNG','image','image/png')]:
            buf = io.BytesIO()
            fixture_page().save(buf, format=fmt)
            upload = await client.post('/api/media', data={'kind':kind}, files={'file':('photo.'+fmt.lower(),buf.getvalue(),mime)})
            assert upload.status_code == 201
            turn = await client.post(f'/api/app-conversations/{thread}/ask/stream',json={
                'text':'اكتب Shelf verification code الموجود في المرفق فقط.', 'media_ids':[upload.json()['id']],
            })
            assert turn.status_code == 200 and 'AMBER-538' in turn.text
            messages = (await client.get(f'/api/app-conversations/{thread}/messages')).json()['items']
            assert messages[-1]['body'] == 'AMBER-538' and messages[-1]['delivery_note']['reader_status'] == 'document_field'

        from app import local_ocr

        async def intentionally_partial(_):
            return local_ocr.OCRRead('الماء ضروري لحياة الإنسان', partial=True)

        monkeypatch.setattr(local_ocr, 'read_page', intentionally_partial)
        uploaded = await client.post('/api/media', data={'kind':'image'}, files={
            'file':('partial.png', buf.getvalue(), 'image/png'),
        })
        turn = await client.post(f'/api/app-conversations/{thread}/ask/stream',json={
            'text':'اقرأ النص المكتوب في الصورة', 'media_ids':[uploaded.json()['id']],
        })
        assert turn.status_code == 200
        messages = (await client.get(f'/api/app-conversations/{thread}/messages')).json()['items']
        assert messages[-1]['body'] == 'الماء ضروري لحياة الإنسان'
        assert 'فيه سطور ما اتقرتش' in messages[-1]['delivery_note']['attachment_note']


def test_verbatim_photo_read_does_not_override_requests_for_reasoning():
    assert document_fields.only_read_image_text('اقرأ النص المكتوب في الصورة')
    assert not document_fields.only_read_image_text('اقرأ الصورة واشرحلي المبدأ')


async def test_missing_line_gets_a_second_read_or_explicit_partial_status(monkeypatch):
    from app import local_ocr

    page = fixture_page()
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 56)
    ImageDraw.Draw(page).text((110, 430), 'Second printed line about rain', font=font, fill='black')
    buf = io.BytesIO()
    page.save(buf, format='PNG')
    reader = local_ocr._recognize
    if local_ocr._engine() is None:
        pytest.skip('takes the actual OCR binary')

    async def simulated_early_stop(config, prepared, psm, seconds):
        if psm == 6:
            return 'Shelf verification code: AMBER-538'
        return await reader(config, prepared, psm, seconds)

    monkeypatch.setattr(local_ocr, '_recognize', simulated_early_stop)
    recovered = await local_ocr.read_page(buf.getvalue())
    assert recovered.text == 'Shelf verification code: AMBER-538\nSecond printed line about rain'

    async def fail_second_attempt(config, prepared, psm, seconds):
        if psm == 6:
            return 'Shelf verification code: AMBER-538'
        return ''

    monkeypatch.setattr(local_ocr, '_recognize', fail_second_attempt)
    partial = await local_ocr.read_page(buf.getvalue())
    assert partial.partial and partial.text == 'Shelf verification code: AMBER-538'


async def test_arabic_fixture_matches_both_lines_with_the_arabic_pack(monkeypatch):
    from app import local_ocr

    if 'ara' not in (local_ocr._engine() or ('', ''))[1]:
        pytest.skip('requires Arabic OCR data')
    path = '/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf'
    from pathlib import Path

    if not Path(path).is_file():
        pytest.skip('Arabic shaping fixture font is absent')
    source = Image.new('RGB', (1600, 900), 'white')
    pen = ImageDraw.Draw(source)
    font = ImageFont.truetype(path, 84)
    lines = ['الماء ضروري لحياة الإنسان', 'تعيش النباتات بفضل الماء والضوء']
    for y, line in zip((240, 400), lines):
        pen.text((1470, y), line, font=font, fill='black', direction='rtl', language='ar', anchor='ra')
    buf = io.BytesIO()
    source.save(buf, format='PNG')
    page = await local_ocr.read_page(buf.getvalue())
    assert page.text.splitlines() == lines
    read = local_ocr._recognize

    async def missing_line(config, image, psm, seconds):
        if psm == 6:
            return lines[0]
        return await read(config, image, psm, seconds)

    monkeypatch.setattr(local_ocr, '_recognize', missing_line)
    restored = await local_ocr.read_page(buf.getvalue())
    assert restored.text.splitlines() == lines, restored


async def test_genuinely_clipped_arabic_row_is_not_passed_off_as_text():
    from app import local_ocr
    from pathlib import Path

    if 'ara' not in (local_ocr._engine() or ('', ''))[1]:
        pytest.skip('requires Arabic OCR data')
    path = '/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf'
    if not Path(path).is_file():
        pytest.skip('Arabic shaping fixture font is absent')
    source = Image.new('RGB', (1600, 900), 'white')
    pen = ImageDraw.Draw(source)
    font = ImageFont.truetype(path, 84)
    for y, line in ((240, 'الماء ضروري لحياة الإنسان'), (400, 'تعيش النباتات بفضل الماء والضوء')):
        pen.text((1470, y), line, font=font, fill='black', direction='rtl', language='ar', anchor='ra')
    cropped = io.BytesIO()
    source.crop((0, 0, 1600, 460)).save(cropped, format='PNG')
    page = await local_ocr.read_page(cropped.getvalue())
    assert page.partial
    assert page.text in ('الماء ضروري لحياة الإنسان', 'الماء ضرورى لحياة الإنسان')
