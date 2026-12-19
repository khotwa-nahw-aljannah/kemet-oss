import io
import shutil
import subprocess
import wave

import pytest

from app import local_stt, transcribe


def wav_bytes():
    out = io.BytesIO()
    with wave.open(out, 'wb') as sample:
        sample.setparams((1, 2, 16000, 0, 'NONE', ''))
        sample.writeframes(b'\x00\x00' * 16000)
    return out.getvalue()


def test_measured_browser_audio_can_use_a_local_engine_only(monkeypatch):
    monkeypatch.setattr(local_stt, 'available', lambda: True)
    verdict = transcribe._privacy_verdict(wav_bytes(), 'audio/wav', personal=True, consented=True)
    assert verdict.allowed and verdict.where == 'local'


def test_browser_audio_without_local_engine_stays_private(monkeypatch):
    monkeypatch.setattr(local_stt, 'available', lambda: False)
    verdict = transcribe._privacy_verdict(wav_bytes(), 'audio/wav', personal=True, consented=True)
    assert not verdict.allowed and 'شخصي' in verdict.reason


def test_headerless_browser_webm_duration_is_measured(tmp_path, monkeypatch):
    ffmpeg = shutil.which('ffmpeg')
    ffprobe = shutil.which('ffprobe')
    if not ffmpeg or not ffprobe:
        pytest.skip('ffmpeg and ffprobe required')
    output = tmp_path / 'webm-live.webm'
    subprocess.run([ffmpeg,'-hide_banner','-loglevel','error','-f','wav','-i','pipe:0',
                    '-live','1','-c:a','libopus',str(output)], input=wav_bytes(), check=True)
    monkeypatch.setattr(local_stt, 'available', lambda: True)
    verdict = transcribe._privacy_verdict(output.read_bytes(), 'audio/webm', personal=True)
    assert verdict.allowed and verdict.where == 'local'


def test_nonlocal_whisper_endpoint_is_not_a_private_engine(monkeypatch):
    monkeypatch.setenv('KEMET_LOCAL_STT_SERVER', 'https://stt.example.com')
    monkeypatch.delenv('KEMET_LOCAL_STT_BIN', raising=False)
    monkeypatch.delenv('KEMET_LOCAL_STT_MODEL', raising=False)
    assert not local_stt.available()


async def test_voice_status_refuses_before_receiving_any_audio(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4

    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient

    from app.media_api import router
    from app.security import get_current_user

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(id=uuid4())
    monkeypatch.setattr(local_stt, 'ready', lambda: False)
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
        response = await client.get('/api/voice/status')
        assert response.status_code == 200
        assert response.json() == {'available': False, 'note': 'تحويل الصوت على السيرفر مش متاح دلوقتي. المايك مفتوحش، ومفيش تسجيل اتبعت. اكتب وأنا أرد.'}
