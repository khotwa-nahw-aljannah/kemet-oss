"""كتابة ملف من كيميت وتسليمه لصاحب الحساب — مسودة تنتظر موافقته.

المسار كامل ومقصود: الملف بيتكتب في مخزن الميديا، وبيتجهّز صف في صندوق
الإرسال (outbox) على قناة تيليجرام، وبيفضل **مسودة** لحد ما صاحب الحساب
يوافق. مفيش إرسال تلقائي هنا: الإرسال قراره.

لو الشات الخاص مش متسجّل في الإعدادات، أو حساب القناة مش موجود، الأداة
بترفض بسطر عربي مفهوم — مش بتكتب ملف على السيرفر ومحدش يشوفه.
"""

from __future__ import annotations

import secrets
from typing import Any
from uuid import UUID

MAX_CHARS = 100_000
KIND_BY_EXTENSION = {"txt": "text/plain", "csv": "text/csv", "md": "text/markdown"}


class FileRefused(RuntimeError):
    """رفض مفهوم بيوصل للمستخدم بالعربي."""


def build_file(name: str, content: str, *, kind: str = "") -> tuple[str, str, bytes]:
    """(اسم الملف، نوعه، بايتاته) — أو رفض مفهوم."""
    text = str(content or "")
    if not text.strip():
        raise FileRefused("مفيش محتوى أكتبه في الملف.")
    if len(text) > MAX_CHARS:
        raise FileRefused(f"المحتوى أطول من الحد ({MAX_CHARS} حرف).")

    raw = str(name or "").strip()
    extension = str(kind or "").strip().lower().lstrip(".")
    if not extension:
        extension = raw.rsplit(".", 1)[-1].lower() if "." in raw else "txt"
    if extension not in KIND_BY_EXTENSION:
        raise FileRefused("أكتب ملفات txt أو csv أو md بس.")
    if not raw:
        raw = f"kemet-{secrets.token_hex(3)}.{extension}"
    elif "." not in raw:
        raw = f"{raw}.{extension}"
    if "/" in raw or "\\" in raw or raw.startswith(".") or ".." in raw:
        raise FileRefused("اسم الملف فيه مسار — اكتب اسم بس.")
    return raw, KIND_BY_EXTENSION[extension], text.encode("utf-8")


async def own_telegram_target(session: Any, owner_id: Any) -> tuple[UUID, UUID]:
    """حساب القناة والمستلم للشات الخاص بتاع صاحب الحساب."""
    from sqlalchemy import text

    from app.config import settings

    chat = str(getattr(settings, "auto_reply_chat_id", "") or "").strip()
    if not chat:
        raise FileRefused("مفيش شات خاص متسجّل، فمش عارف أبعت الملف فين.")
    account = (
        await session.execute(
            text(
                "SELECT id FROM public.kemet_connector_accounts "
                "WHERE owner_id = :owner AND provider = 'telegram' "
                "AND status = 'active' ORDER BY created_at LIMIT 1"
            ),
            {"owner": owner_id},
        )
    ).first()
    if account is None:
        raise FileRefused("مفيش حساب تيليجرام مربوط بصاحب الحساب.")
    recipient = (
        await session.execute(
            text(
                "SELECT id FROM public.kemet_trusted_recipients "
                "WHERE owner_id = :owner AND connector_account_id = :account "
                "AND provider = 'telegram' AND provider_recipient_id = :chat "
                "AND revoked_at IS NULL"
            ),
            {"owner": owner_id, "account": account[0], "chat": chat},
        )
    ).first()
    if recipient is None:
        raise FileRefused("الشات الخاص مش مسجّل كمستلم موثوق، فمش هبعتله ملف.")
    return UUID(str(account[0])), UUID(str(recipient[0]))


async def write_file(
    session: Any,
    *,
    owner_id: Any,
    name: str,
    content: str,
    caption: str = "",
    idempotency_key: str = "",
) -> dict[str, Any]:
    """يكتب الملف ويجهّز مسودة إرسال. مفيش إرسال قبل الموافقة."""
    from app.config import settings
    from app.media import MediaStore, media_payload
    from app.outbox_repository import OutboxRepository

    filename, mime_type, data = build_file(name, content)
    owner = UUID(str(owner_id))
    record = await MediaStore(session, data_dir=settings.data_dir).save(
        owner_id=owner,
        kind="document",
        filename=filename,
        mime_type=mime_type,
        data=data,
        source="generated",
    )
    connector_id, recipient_id = await own_telegram_target(session, owner)
    key = idempotency_key or (
        f"file:{record['sha256'][:16]}:{secrets.token_hex(4)}")
    draft = await OutboxRepository(session).create_draft(
        owner_id=owner,
        connector_account_id=connector_id,
        recipient_id=recipient_id,
        provider="telegram",
        message_kind="document",
        payload=media_payload(record, caption or "الملف اللي طلبته."),
        idempotency_key=key,
    )
    return {
        "filename": filename,
        "mime_type": mime_type,
        "byte_size": len(data),
        "media_id": str(record["id"]),
        "outbox_id": str(draft["id"]),
        "status": draft["status"],
        "payload_digest": draft["payload_digest"],
        "caption": (caption or "الملف اللي طلبته."),
    }
