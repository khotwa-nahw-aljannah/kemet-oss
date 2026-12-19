"""Speech to text for inbound voice notes.

Uses the OpenAI-compatible /audio/transcriptions endpoint on the same base
URL and key as the brain, so Groq's free Whisper powers both with one key.

Everything here is best effort. transcribe_voice never raises: any problem
comes back as a status, the caller keeps the plain "[voice message]" label,
and the webhook is never blocked or failed.

Caps (defaults, set in config): 4 MB and 180 seconds per note. The length
is read from the Ogg/Opus header (WhatsApp and Telegram voice notes), and
Telegram also reports it. Anything over a cap is not sent to the provider.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

import httpx
from sqlalchemy import text

from app import local_stt

logger = logging.getLogger(__name__)

TRANSCRIPT_MAX_CHARACTERS = 3000

# اللي بيتقال للطالب لما التحويل المحلي مش متاح: مفيش إرسال صامت للسحابة.
VOICE_REFUSED_LINE = "الصوت مش هيتحول دلوقتي — ابعت كتابة وأنا أرد."

# علامة على العنصر: النص اللي في inbound_text جاي من تحويل صوت.
VOICE_TRANSCRIPT = "voice_transcript"


@dataclass(frozen=True)
class Transcript:
    status: str  # ok | no_key | too_big | too_long | failed
    text: str = ""


def ogg_duration_seconds(data: bytes) -> float | None:
    """Length of an Ogg Opus file from the last page's granule position."""
    if not data.startswith(b"OggS"):
        return None
    index = data.rfind(b"OggS")
    if index < 0 or index + 14 > len(data):
        return None
    granule = int.from_bytes(data[index + 6 : index + 14], "little", signed=True)
    if granule <= 0:
        return None
    return granule / 48000.0


def _clean(value: str | None, key: str) -> str:
    out = (value or "").strip()
    if key:
        out = out.replace(key, "***")
    return out


async def transcribe_voice(
    data: bytes,
    *,
    base_url: str,
    api_key: str,
    model: str,
    max_bytes: int,
    max_seconds: int,
    timeout: float,
    mime_type: str | None = None,
    known_seconds: float | None = None,
    client: httpx.AsyncClient | None = None,
) -> Transcript:
    try:
        if not (base_url or "").strip() or not (api_key or "").strip():
            return Transcript("no_key")
        if len(data) > max_bytes:
            return Transcript("too_big")
        seconds = known_seconds
        if seconds is None:
            seconds = ogg_duration_seconds(data)
        if seconds is not None and seconds > max_seconds:
            return Transcript("too_long")

        is_ogg = data.startswith(b"OggS")
        filename = "voice.ogg" if is_ogg else "voice.m4a"
        mime = mime_type or ("audio/ogg" if is_ogg else "audio/mp4")
        url = base_url.rstrip("/") + "/audio/transcriptions"
        owns = client is None
        http = client or httpx.AsyncClient(timeout=timeout)
        try:
            response = await http.post(
                url,
                headers={"Authorization": f"Bearer {api_key.strip()}"},
                data={"model": model, "response_format": "json"},
                files={"file": (filename, data, mime)},
                timeout=timeout,
            )
        finally:
            if owns:
                await http.aclose()
        if response.status_code >= 400:
            logger.warning("transcription rejected: HTTP %s", response.status_code)
            return Transcript("failed")
        body: Any = response.json()
        spoken = body.get("text") if isinstance(body, dict) else None
        spoken = _clean(spoken, api_key)
        if not spoken:
            return Transcript("failed")
        return Transcript("ok", spoken[:TRANSCRIPT_MAX_CHARACTERS])
    except Exception as exc:  # never raise into the webhook
        logger.warning("transcription failed: %s", type(exc).__name__)
        return Transcript("failed")


def _suffix(mime: str) -> str:
    """امتداد الملف المؤقت حسب نوع الوسيط."""
    kind = (mime or "").lower()
    if "ogg" in kind:
        return ".ogg"
    if "mp4" in kind or "m4a" in kind:
        return ".m4a"
    if "mpeg" in kind or "mp3" in kind:
        return ".mp3"
    if "wav" in kind:
        return ".wav"
    return ".bin"


_AUDIO_DEMUXERS = {
    "audio/webm": "matroska", "video/webm": "matroska", "audio/wav": "wav", "audio/x-wav": "wav",
    "audio/ogg": "ogg", "audio/mp4": "mov", "audio/aac": "aac", "audio/mpeg": "mp3",
    "audio/amr": "amr", "audio/flac": "flac",
}


def _measured_browser_audio_seconds(data: bytes, mime: str) -> float:
    import json
    import math
    import shutil
    import subprocess

    kind = _AUDIO_DEMUXERS.get(str(mime or "").split(";", 1)[0].lower())
    probe = shutil.which("ffprobe")
    if not kind or not probe:
        return 0.0
    try:
        result = subprocess.run([
            probe, "-v", "error", "-f", kind, "-protocol_whitelist", "pipe", "-i", "pipe:0",
            "-select_streams", "a:0", "-show_entries", "format=duration:packet=pts_time,duration_time",
            "-of", "json",
        ], input=data, capture_output=True, timeout=4, check=True)
        parsed = json.loads(result.stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0.0

    def number(value):
        try:
            n = float(value)
            return n if math.isfinite(n) else None
        except (TypeError, ValueError):
            return None

    packets = parsed.get("packets") or []
    if not packets:
        return 0.0
    elapsed = number((parsed.get("format") or {}).get("duration")) or 0.0
    first, last = float("inf"), float("-inf")
    for packet in packets:
        start = number(packet.get("pts_time"))
        if start is not None:
            first = min(first, start)
            last = max(last, start + (number(packet.get("duration_time")) or 0.0))
    if math.isfinite(first) and math.isfinite(last) and last >= first:
        elapsed = max(elapsed, last - min(0.0, first))
    return elapsed


def _privacy_verdict(data: bytes, mime: str, *, personal: bool = True,
                     consented: bool | None = None) -> Any:
    """قرار kemet_ext.transcribe على نفس البايتات اللي هتتبعت.

    الملف بيتكتب مؤقتًا عشان القاعدة تقيس المدة من الملف نفسه، والملف
    بيتمسح بعد القرار.
    """
    import os
    import tempfile

    from kemet_ext import transcribe as rules

    suffix = ".ogg" if "ogg" in (mime or "") else ".bin"
    handle = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    try:
        handle.write(data)
        handle.close()
        job = rules.AudioJob(
            path=handle.name, seconds=0.0, personal=personal,
            consented=_voice_consent() if consented is None else consented,
        )
        return rules.decide(job, local=local_stt.available(),
                            probe=lambda _: _measured_browser_audio_seconds(data, mime))
    finally:
        try:
            os.unlink(handle.name)
        except OSError:
            pass


def _keep_transcripts() -> bool:
    """تخزين نص الفويس قرار صريح لصاحب الحساب، مش الافتراضي."""
    import os

    return (os.environ.get("KEMET_TRANSCRIPT_KEEP") or "").strip() == "1"


def _voice_consent() -> bool:
    """موافقة صريحة على الإرسال لبرّه. مفيش موافقة مسجّلة = مفيش إرسال."""
    import os

    return (os.environ.get("KEMET_VOICE_REMOTE_CONSENT") or "").strip() == "1"


GROQ_BASE_URL = "https://api.groq.com/openai/v1"
GROQ_KEY_ENVS = ("KEMET_GROQ_API_KEY", "KEMET_GROQ_KEY")


def stt_target(llm: dict[str, Any], settings: Any) -> tuple[str, str, str]:
    """فين يتبعت الصوت ومفتاحه: جروق الأول لو مفتاحه متظبّط، وإلا إعدادات المخ."""
    import os

    model = getattr(settings, "stt_model", "whisper-large-v3-turbo")
    for name in GROQ_KEY_ENVS:
        key = os.environ.get(name, "").strip()
        if key:
            return GROQ_BASE_URL, key, model
    return (str(llm.get("llm_base_url") or ""), str(llm.get("llm_api_key") or ""), model)


async def _llm_values(session_factory: Any, settings: Any, owner_id: Any) -> dict:
    from app.settings_repository import SettingsRepository

    async with session_factory() as session:
        return await SettingsRepository(
            session, app_settings=settings
        ).effective_llm(owner_id)


async def transcribe_inbound_item(
    session_factory: Any,
    *,
    settings: Any,
    item: dict[str, Any],
    adapter_override: Any = None,
    client: httpx.AsyncClient | None = None,
) -> Transcript | None:
    """Download and transcribe one collected inbound voice item.

    Returns None when the item is not a voice note. On success the
    transcript is saved on the inbound message row and also set as the
    item's inbound_text, so the brain answers what was actually said.
    """
    kind = item.get("message_kind")
    media_ref = item.get("media_ref")
    if kind not in ("voice", "audio") or not media_ref:
        return None

    async def run() -> Transcript:
        account = item["account"]
        llm = await _llm_values(session_factory, settings, account["owner_id"])
        base_url, api_key, model = stt_target(llm, settings)
        if not api_key or not base_url:
            return Transcript("no_key")
        max_bytes = int(getattr(settings, "stt_max_bytes", 4 * 1024 * 1024))
        adapter = adapter_override
        if adapter is None:
            adapter = await _build_adapter(session_factory, item, settings)
        if item["provider"] == "telegram":
            data, mime = await adapter.fetch_file(media_ref, max_bytes=max_bytes)
        else:
            data, mime = await adapter.fetch_media(media_ref, max_bytes=max_bytes)

        # بوابة الخصوصية: الصوت كلام شخصي، والتحويل السحابي بيستخدم الطلب
        # لتحسين منتجات المزوّد. القاعدة في kemet_ext.transcribe هي المرجع،
        # وبتتنفذ هنا على المسار الحقيقي قبل أي إرسال.
        verdict = await asyncio.to_thread(_privacy_verdict, data, mime)
        if verdict.allowed and verdict.where == "local":
            # التحويل على الجهاز: مفيش أي إرسال لبرّه.
            spoken = await asyncio.to_thread(local_stt.transcribe_bytes, data, suffix=_suffix(mime))
            if spoken:
                return Transcript("ok", spoken[:TRANSCRIPT_MAX_CHARACTERS])
            logger.info("local transcription produced nothing")
            return Transcript("refused", VOICE_REFUSED_LINE)
        # `local` مش متاح؟ مفيش تحويل لـ«سحابي» بدلًا منه: بنرفض بأدب.
        if not verdict.allowed or verdict.where != "remote":
            logger.info("voice transcription refused: %s", verdict.reason)
            # الرفض بيتقال للطالب بجملة تنفعه، مش بيتسكت عنه.
            return Transcript("refused", VOICE_REFUSED_LINE)

        return await transcribe_voice(
            data,
            base_url=base_url,
            api_key=api_key,
            model=model,
            max_bytes=max_bytes,
            max_seconds=int(getattr(settings, "stt_max_seconds", 180)),
            timeout=float(getattr(settings, "stt_timeout_seconds", 20.0)),
            mime_type=mime,
            known_seconds=item.get("duration_seconds"),
            client=client,
        )

    budget = float(getattr(settings, "stt_timeout_seconds", 20.0)) + 5
    try:
        result = await asyncio.wait_for(run(), timeout=budget)
    except ValueError:
        result = Transcript("too_big")
    except Exception as exc:
        logger.warning("voice note could not be transcribed: %s", type(exc).__name__)
        result = Transcript("failed")

    # نص الرسالة الصوتية هو كلام المستخدم نفسه، فمابيتخزنش افتراضيًا: بيتسجل
    # الحالة بس، والنص بيعيش في الذاكرة لحد الرد. التخزين بيحصل بس لو صاحب
    # الحساب فعّله صريح بـKEMET_TRANSCRIPT_KEEP=1.
    stored_text = (
        (result.text or None)
        if result.status == "ok" and _keep_transcripts()
        else None
    )

    try:
        async with session_factory() as session:
            await session.execute(
                text(
                    """
                    UPDATE public.kemet_inbound_messages
                    SET transcript = :t, transcript_status = :s
                    WHERE connector_account_id = :a
                      AND provider_message_id = :m
                    """
                ),
                {
                    "t": stored_text,
                    "s": result.status,
                    "a": item["account"]["id"],
                    "m": item["provider_message_id"],
                },
            )
            await session.commit()
    except Exception as exc:
        logger.warning("saving transcript failed: %s", type(exc).__name__)

    if result.status == "ok":
        item["inbound_text"] = result.text
        # علامة إن النص ده جاي من تحويل صوت، مش من كلام مكتوب: التحويل بيغلط،
        # فمفيش رد تلقائي على كلمة ممكن تكون اتسمعت غلط.
        item["inbound_source"] = VOICE_TRANSCRIPT
    return result


def needs_confirmation(item: dict[str, Any]) -> bool:
    """النص ده جاي من تحويل صوت؟ لو أيوه، أي رد عليه بيستنى موافقة المستخدم."""
    return str(item.get("inbound_source") or "") == VOICE_TRANSCRIPT


async def _build_adapter(
    session_factory: Any, item: dict[str, Any], settings: Any = None
) -> Any:
    from app.adapters.telegram import TelegramAdapter
    from app.provider_credentials import ComposedSecretResolver
    from app.adapters.whatsapp import WhatsAppAdapter

    async with session_factory() as session:
        row = (
            await session.execute(
                text(
                    "SELECT credential_ref, external_account_id "
                    "FROM public.kemet_connector_accounts WHERE id = :a"
                ),
                {"a": item["account"]["id"]},
            )
        ).mappings().first()
    if row is None:
        raise ValueError("account not found")
    credential = await ComposedSecretResolver(session_factory, settings).resolve(
        row["credential_ref"]
    )
    if item["provider"] == "telegram":
        return TelegramAdapter(credential=credential)
    return WhatsAppAdapter(
        credential=credential, phone_number_id=str(row["external_account_id"])
    )


async def transcribe_uploaded(
    session_factory: Any,
    *,
    settings: Any,
    owner_id: Any,
    data: bytes,
    mime_type: str,
    personal: bool = True,
    client: httpx.AsyncClient | None = None,
) -> Transcript:
    """تحويل تسجيل رفعه صاحب الحساب من التطبيق (مش فويس نوت وارد).

    نفس بوابة الخصوصية بالحرف: `kemet_ext.transcribe.decide` هي المرجع.
    - تسجيل فيه كلام شخصي (`personal=True`) بيتحوّل محليًا بس، ومفيش إرسال
      سحابي حتى لو الموافقة متفعّلة.
    - تسجيل مش شخصي محتاج موافقة صريحة (`KEMET_VOICE_REMOTE_CONSENT=1`)
      وإلا بيرجع `refused` بجملة تقول السبب.
    - مفيش مفتاح موديل؟ `no_key`. مفيش صوت مفهوم؟ `failed`.
    """
    verdict = await asyncio.to_thread(_privacy_verdict, data, mime_type, personal=personal)
    if not verdict.allowed:
        logger.info("uploaded audio refused: %s", verdict.reason)
        return Transcript("refused", verdict.reason or VOICE_REFUSED_LINE)

    if verdict.where == "local":
        spoken = await asyncio.to_thread(local_stt.transcribe_bytes, data, suffix=_suffix(mime_type))
        if spoken:
            return Transcript("ok", spoken[:TRANSCRIPT_MAX_CHARACTERS])
        return Transcript("refused", VOICE_REFUSED_LINE)

    llm = await _llm_values(session_factory, settings, owner_id)
    base_url, api_key, model = stt_target(llm, settings)
    if not api_key or not base_url:
        return Transcript("no_key")
    return await transcribe_voice(
        data,
        base_url=base_url,
        api_key=api_key,
        model=model,
        max_bytes=int(getattr(settings, "stt_max_bytes", 4 * 1024 * 1024)),
        max_seconds=int(getattr(settings, "stt_max_seconds", 180)),
        timeout=float(getattr(settings, "stt_timeout_seconds", 20.0)),
        mime_type=mime_type,
        client=client,
    )


UPLOAD_NOTES = {
    "ok": "الصوت اتحوّل على السيرفر.",
    "no_key": "مفيش مفتاح موديل متاح دلوقتي — اكتب اللي عايزه وأنا أرد.",
    "too_big": "التسجيل أكبر من المسموح — سجّل حتة أقصر.",
    "too_long": "التسجيل أطول من المسموح — سجّل حتة أقصر.",
    "refused": "التحويل السحابي مقفول — الصوت مش هيطلع لبرّه.",
    "failed": "مقدرتش أحوّل التسجيل — جرّب تاني أو اكتب.",
}


def upload_note(result: Transcript) -> str:
    """سطر عربي للمستخدم على حسب نتيجة التحويل (مفيش تخمين)."""
    if result.status == "refused" and result.text and result.text != VOICE_REFUSED_LINE:
        return result.text
    return UPLOAD_NOTES.get(result.status, UPLOAD_NOTES["failed"])
