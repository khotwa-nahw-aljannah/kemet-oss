"""Upload a file, then draft it into a conversation. Approval and delivery
use the same endpoints and worker as text."""

from __future__ import annotations

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, UploadFile, Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import _error, _get_owner_recipient, _owner_id
from app.config import settings
from app.db import get_session
from app.media import (
    MAX_BYTES,
    MEDIA_KINDS,
    MediaError,
    MediaStore,
    media_payload,
)
from app.outbox_repository import (
    OutboxConflict,
    OutboxError,
    OutboxNotFound,
    OutboxRepository,
)
from app.security import get_current_user

router = APIRouter(prefix="/api", tags=["KEMET Media"])


class MediaDraftRequest(BaseModel):
    media_id: UUID
    caption: str | None = Field(default=None, max_length=1000)


def _session_factory_for(session: AsyncSession):
    """مصنع جلسات لنفس القاعدة — التحويل بيفتح جلسته لوحده."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    return async_sessionmaker(bind=session.get_bind(), expire_on_commit=False)


def _public(record: dict) -> dict:
    return {
        "id": str(record["id"]),
        "kind": record["kind"],
        "filename": record["filename"],
        "mime_type": record["mime_type"],
        "byte_size": record["byte_size"],
        "sha256": record["sha256"],
    }


@router.get("/media/{media_id}")
async def read_media(
    media_id: UUID,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """ملف من مخزن الوسائط لصاحبه بس — الواجهة بتعرض صورة كيميت من هنا."""
    store = MediaStore(session, data_dir=settings.data_dir)
    record = await store.get(owner_id=_owner_id(user), media_id=media_id)
    if record is None:
        raise _error("not_found", "الملف مش موجود.", 404)
    try:
        record, data = await store.read(
            owner_id=_owner_id(user), media_id=media_id,
            expected_sha256=record["sha256"])
    except MediaError as exc:
        raise _error("unreadable", str(exc), 410) from exc
    return Response(
        content=data,
        media_type=str(record["mime_type"] or "application/octet-stream"),
        headers={"Cache-Control": "private, max-age=86400"},
    )


@router.post("/media", status_code=201)
async def upload_media(
    kind: str = Form(...),
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    owner_id = _owner_id(user)
    if kind not in MEDIA_KINDS:
        raise _error("invalid_kind", "kind must be image, document, audio or voice.", 422)

    # Read one byte past the limit so an oversized upload is refused
    # without pulling all of it into memory.
    data = await file.read(MAX_BYTES[kind] + 1)
    try:
        record = await MediaStore(
            session, data_dir=settings.data_dir
        ).save(
            owner_id=owner_id,
            kind=kind,
            filename=file.filename,
            mime_type=(file.content_type or "").split(";")[0].strip().lower(),
            data=data,
        )
    except MediaError as exc:
        raise _error("invalid_media", str(exc), 422)

    await session.commit()
    body = _public(record)
    # المستخدم لازم يشوف إيه اللي اتقرا فعلًا من ملفه قبل ما الموديل يشوفه.
    try:
        from app import extract as extract_module

        extracted = extract_module.extract(data, record["mime_type"])
        body["extracted_text"] = extracted.text
        body["text_note"] = extracted.note()
        body["needs_ocr"] = extracted.needs_ocr
    except Exception:  # noqa: BLE001 — القراءة بتفشل مابتوقفش الرفع
        body["extracted_text"] = ""
        body["text_note"] = "اترفع، بس مقدرتش أقرا نص منه."
        body["needs_ocr"] = False
    return body


class TranscribeRequest(BaseModel):
    media_id: UUID
    personal: bool = True          # الافتراضي: كلام صاحب الحساب نفسه


@router.get("/voice/status")
async def voice_status(user=Depends(get_current_user)):
    """Before requesting a microphone, check private transcription readiness."""
    import asyncio

    from app import local_stt

    ready = await asyncio.to_thread(local_stt.ready)
    return {"available": ready, "note": "" if ready else "تحويل الصوت على السيرفر مش متاح دلوقتي. المايك مفتوحش، ومفيش تسجيل اتبعت. اكتب وأنا أرد."}


@router.post("/voice/turn")
async def voice_turn(
    file: UploadFile = File(...),
    personal: bool = Form(True),
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """دورة مكالمة واحدة: صوت المستخدم → نص → رد → نص الرد."""
    from app import transcribe as transcribe_module
    from app.api import _plain_reply

    limit = int(getattr(settings, "stt_max_bytes", 4 * 1024 * 1024))
    data = await file.read(limit + 1)
    mime = (file.content_type or "audio/webm").split(";")[0].strip().lower()
    if not data:
        raise _error("invalid_media", "التسجيل فاضي", 422)

    result = await transcribe_module.transcribe_uploaded(
        _session_factory_for(session), settings=settings,
        owner_id=_owner_id(user), data=data, mime_type=mime,
        personal=bool(personal),
    )
    note = transcribe_module.upload_note(result)
    if result.status != "ok":
        return {"converted": False, "transcript": "", "reply": "",
                "status": result.status, "note": note}

    reply = await _plain_reply(result.text)
    return {"converted": True, "transcript": result.text, "reply": reply,
            "status": "ok", "note": note}


@router.post("/transcribe")
async def transcribe_media(
    body: TranscribeRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """تحويل تسجيل صوتي على السيرفر — بنفس بوابة الخصوصية الموجودة.

    التحويل السحابي مقفول افتراضيًا: تسجيل شخصي بيتحوّل محليًا بس، وتسجيل
    مش شخصي محتاج `KEMET_VOICE_REMOTE_CONSENT=1`. من غير كده الرد بيقول
    الحقيقة (`converted: false` + سبب عربي) بدل نص مخترع.
    """
    from app import transcribe as transcribe_module

    owner_id = _owner_id(user)
    store = MediaStore(session, data_dir=settings.data_dir)
    try:
        record, data = await store.read(
            owner_id=owner_id, media_id=body.media_id, expected_sha256=None
        )
    except MediaError as exc:
        raise _error("invalid_media", str(exc), 422) from exc
    if record is None:
        raise _error("media_not_found", "File was not found.", 404)

    result = await transcribe_module.transcribe_uploaded(
        _session_factory_for(session), settings=settings, owner_id=owner_id,
        data=data, mime_type=str(record.get("mime_type") or ""),
        personal=bool(body.personal),
    )
    note = transcribe_module.upload_note(result)
    converted = result.status == "ok"
    return {"converted": converted,
            "text": result.text if converted else "",
            "status": result.status,
            "note": note}


@router.post(
    "/conversations/{conversation_id}/media-draft",
    status_code=201,
)
async def create_media_draft(
    conversation_id: UUID,
    body: MediaDraftRequest,
    session: AsyncSession = Depends(get_session),
    user=Depends(get_current_user),
):
    """A draft that carries an uploaded file. It still waits for approval."""
    owner_id = _owner_id(user)

    recipient = await _get_owner_recipient(
        session, owner_id=owner_id, recipient_id=conversation_id
    )
    if recipient is None:
        raise _error("conversation_not_found", "Conversation was not found.", 404)

    record = await MediaStore(session, data_dir=settings.data_dir).get(
        owner_id=owner_id, media_id=body.media_id
    )
    if record is None:
        raise _error("media_not_found", "File was not found.", 404)

    if body.caption and record["kind"] in {"audio", "voice"}:
        raise _error(
            "caption_not_allowed",
            "Audio and voice messages cannot carry a caption.",
            422,
        )

    try:
        created = await OutboxRepository(session).create_draft(
            owner_id=owner_id,
            connector_account_id=UUID(str(recipient["connector_account_id"])),
            recipient_id=conversation_id,
            provider=str(recipient["provider"]),
            message_kind=record["kind"],
            payload=media_payload(record, body.caption),
            idempotency_key=f"media-draft:{uuid4().hex}",
        )
        await session.commit()
    except OutboxConflict as exc:
        await session.rollback()
        raise _error("outbox_conflict", str(exc), 409)
    except OutboxNotFound as exc:
        await session.rollback()
        raise _error("not_found", str(exc), 404)
    except OutboxError as exc:
        await session.rollback()
        raise _error("outbox_error", str(exc), 400)

    return {
        "id": str(created["id"]),
        "status": created.get("status", "draft"),
        "delivery_outcome": created.get("delivery_outcome", "pending"),
        "payload_digest": created["payload_digest"],
        "message_kind": record["kind"],
    }
