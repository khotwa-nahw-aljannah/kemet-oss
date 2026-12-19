"""Text to speech for rings. Optional.

Two free engines, no account and no key, tried in this order:

1. edge-tts (pip install edge-tts): the voice Microsoft Edge uses for
   "read aloud". Egyptian Arabic voices (ar-EG-SalmaNeural by default).
   It is an unofficial use of that service, so it can be blocked or change
   without notice. Some networks (including the one this was built on) get
   a 403 from it.
2. gTTS (pip install gTTS): Google Translate's voice. Arabic ("ar"), a
   standard voice rather than an Egyptian one.

If both fail, or neither is installed, the caller sends the ring as text.

Output: MP3 from the service. When ffmpeg is installed the audio is
converted to OGG/Opus mono, which is what makes WhatsApp and Telegram show
a real voice-note bubble. Without ffmpeg an MP3 is sent, which both accept
but WhatsApp shows as an audio file instead of a voice note.
"""

from __future__ import annotations

import asyncio
import importlib.util
import shutil
import tempfile
from pathlib import Path

DEFAULT_VOICE = "ar-EG-SalmaNeural"
DEFAULT_LANGUAGE = "ar"
MAX_CHARACTERS = 500


class TTSUnavailable(Exception):
    """No speech engine is installed or it could not produce audio."""


def _has(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def installed() -> bool:
    """Any speech engine at all."""
    return _has("edge_tts") or _has("gtts")


def engines() -> dict[str, bool]:
    return {"edge": _has("edge_tts"), "gtts": _has("gtts")}


def ffmpeg_path() -> str | None:
    return shutil.which("ffmpeg")


async def _edge_mp3(text: str, voice: str) -> bytes:
    import edge_tts

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "speech.mp3"
        try:
            await asyncio.wait_for(
                edge_tts.Communicate(text, voice).save(str(target)),
                timeout=30,
            )
        except Exception as exc:
            raise TTSUnavailable(
                f"Speech service failed ({type(exc).__name__})."
            ) from exc
        data = target.read_bytes() if target.exists() else b""
    if not data:
        raise TTSUnavailable("Speech service returned no audio.")
    return data


async def _gtts_mp3(text: str, language: str) -> bytes:
    from gtts import gTTS

    def run() -> bytes:
        import io

        buffer = io.BytesIO()
        gTTS(text=text, lang=language or "ar").write_to_fp(buffer)
        return buffer.getvalue()

    try:
        data = await asyncio.wait_for(asyncio.to_thread(run), timeout=30)
    except Exception as exc:
        raise TTSUnavailable(
            f"Speech service failed ({type(exc).__name__})."
        ) from exc
    if not data:
        raise TTSUnavailable("Speech service returned no audio.")
    return data


async def _to_ogg_opus(mp3: bytes, ffmpeg: str) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "in.mp3"
        target = Path(tmp) / "out.ogg"
        source.write_bytes(mp3)
        process = await asyncio.create_subprocess_exec(
            ffmpeg, "-loglevel", "error", "-y", "-i", str(source),
            "-c:a", "libopus", "-b:a", "24k", "-ar", "48000", "-ac", "1",
            str(target),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            await asyncio.wait_for(process.wait(), timeout=30)
        except asyncio.TimeoutError:
            process.kill()
            raise TTSUnavailable("Audio conversion timed out.")
        if process.returncode != 0 or not target.exists():
            raise TTSUnavailable("Audio conversion failed.")
        return target.read_bytes()


async def synthesize(
    text: str,
    *,
    voice: str = DEFAULT_VOICE,
    language: str = DEFAULT_LANGUAGE,
) -> tuple[bytes, str]:
    """Speech for `text`. Returns (audio bytes, mime type)."""
    text = (text or "").strip()
    if not text:
        raise TTSUnavailable("There is nothing to say.")
    if len(text) > MAX_CHARACTERS:
        raise TTSUnavailable(f"Text is longer than {MAX_CHARACTERS} characters.")
    if not installed():
        raise TTSUnavailable(
            "Text to speech is not installed "
            "(pip install -r requirements-optional.txt)."
        )

    mp3: bytes | None = None
    errors: list[str] = []

    if _has("edge_tts"):
        try:
            mp3 = await _edge_mp3(text, voice or DEFAULT_VOICE)
        except TTSUnavailable as exc:
            errors.append(str(exc))

    if mp3 is None and _has("gtts"):
        try:
            mp3 = await _gtts_mp3(text, language)
        except TTSUnavailable as exc:
            errors.append(str(exc))

    if mp3 is None:
        raise TTSUnavailable("; ".join(errors) or "No speech engine worked.")

    ffmpeg = ffmpeg_path()
    if ffmpeg:
        try:
            return await _to_ogg_opus(mp3, ffmpeg), "audio/ogg"
        except TTSUnavailable:
            pass  # fall back to the MP3 rather than losing the ring
    return mp3, "audio/mpeg"
