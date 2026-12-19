"""Files a draft can carry.

Bytes live on disk under KEMET_DATA_DIR/media, named by a random id, never
by the uploaded file name. The database row keeps the kind, size and a
SHA-256. The outbox payload carries that SHA-256, and the payload digest
the owner approves covers it, so approval pins the exact bytes: swapping
the file afterwards makes the send fail instead of sending something the
owner did not see.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

MEDIA_KINDS = ("image", "document", "audio", "voice", "video")

# Conservative limits that fit both providers' documented caps.
MAX_BYTES = {
    "image": 5 * 1024 * 1024,
    "document": 20 * 1024 * 1024,
    "audio": 16 * 1024 * 1024,
    "voice": 16 * 1024 * 1024,
    "video": 20 * 1024 * 1024,
}

ALLOWED_MIME = {
    "image": {"image/jpeg", "image/png"},
    "audio": {
        "audio/mpeg",
        "audio/ogg",
        "audio/mp4",
        "audio/aac",
        "audio/amr",
    },
    "voice": {"audio/ogg", "audio/mpeg"},
    "video": {"video/mp4"},
    "document": {
        "application/pdf",
        # تطبيق صغير كملف واحد: ملف HTML مكتفي بذاته بيتبعت كدوكيومنت.
        # (١٩ ديسمبر ٢٠٢٦ — قرار الوالد: المرحلة الأولى ملف واحد.)
        "text/html",
        "text/plain",
        "text/csv",
        "text/markdown",
        "application/zip",
        "application/msword",
        "application/vnd.ms-excel",
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    },
}

EXTENSION = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "audio/ogg": ".ogg",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".m4a",
    "audio/aac": ".aac",
    "audio/amr": ".amr",
    "application/pdf": ".pdf",
    "text/html": ".html",
    "video/mp4": ".mp4",
}


class MediaError(ValueError):
    """The file cannot be used as given."""


def clean_filename(name: str | None, mime_type: str) -> str:
    base = re.sub(r"[^\w.\- ]", "_", (name or "").strip(), flags=re.UNICODE)
    base = base.replace("..", "_").strip(" .")[:100]
    if not base:
        base = "file" + EXTENSION.get(mime_type, "")
    return base


def _sniff_ok(mime_type: str, data: bytes) -> bool:
    """Reject files whose bytes contradict their claimed type."""
    head = data[:12]
    if mime_type == "image/jpeg":
        return head.startswith(b"\xff\xd8\xff")
    if mime_type == "image/png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if mime_type == "audio/ogg":
        return head.startswith(b"OggS")
    if mime_type == "application/pdf":
        return head.startswith(b"%PDF")
    if mime_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
        # xlsx = zip. ملف بيقول xlsx ومش zip مرفوض قبل ما يتخزن.
        return head.startswith(b"PK\x03\x04")
    if mime_type == "video/mp4":
        # The ftyp box sits at bytes 4 to 8 in every MP4.
        return data[4:8] == b"ftyp"
    if mime_type == "audio/mpeg":
        return head.startswith(b"ID3") or (
            len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0
        )
    return True


def validate(kind: str, mime_type: str, data: bytes) -> None:
    if kind not in MEDIA_KINDS:
        raise MediaError("Unknown media kind.")
    if not data:
        raise MediaError("The file is empty.")
    if len(data) > MAX_BYTES[kind]:
        raise MediaError(
            f"The file is too big for {kind} "
            f"(limit {MAX_BYTES[kind] // (1024 * 1024)} MB)."
        )
    if mime_type not in ALLOWED_MIME[kind]:
        raise MediaError(f"File type {mime_type} is not allowed for {kind}.")
    if not _sniff_ok(mime_type, data):
        raise MediaError("The file contents do not match its type.")


# سقف تخزين البايتس جوه القاعدة: الصور ٥٠٠-٦٠٠ ك.ب، وأي حاجة أكبر بتفضل
# على القرص بس عشان الجدول مايتضخّمش. (١٨ ديسمبر ٢٠٢٦)
MAX_DB_BYTES = 2 * 1024 * 1024


def media_directory(data_dir: str) -> Path:
    path = Path(data_dir or "./data") / "media"
    path.mkdir(parents=True, exist_ok=True)
    return path


class MediaStore:
    def __init__(self, session: AsyncSession, *, data_dir: str):
        self.session = session
        self.data_dir = data_dir

    async def save(
        self,
        *,
        owner_id: UUID,
        kind: str,
        filename: str | None,
        mime_type: str,
        data: bytes,
        source: str = "upload",
    ) -> dict[str, Any]:
        validate(kind, mime_type, data)
        digest = hashlib.sha256(data).hexdigest()
        storage_name = secrets.token_hex(16)
        (media_directory(self.data_dir) / storage_name).write_bytes(data)
        await self._ensure_bytes_column()

        result = await self.session.execute(
            text(
                """
                INSERT INTO public.kemet_media_files
                    (owner_id, kind, filename, mime_type, byte_size,
                     sha256, storage_name, source, data)
                VALUES (:owner_id, :kind, :filename, :mime, :size,
                        :sha, :storage, :source, :data)
                RETURNING *
                """
            ),
            {
                "owner_id": owner_id,
                "kind": kind,
                "filename": clean_filename(filename, mime_type),
                "mime": mime_type,
                "size": len(data),
                "sha": digest,
                "storage": storage_name,
                "source": source,
                "data": data if len(data) <= MAX_DB_BYTES else None,
            },
        )
        return dict(result.mappings().one())

    async def _ensure_bytes_column(self) -> None:
        """عمود البايتس بيتضاف مرة واحدة على قاعدة شغالة قديمة."""
        if getattr(self, "_bytes_column_ready", False):
            return
        await self.session.execute(text(
            "ALTER TABLE public.kemet_media_files "
            "ADD COLUMN IF NOT EXISTS data bytea"
        ))
        await self.session.commit()
        self._bytes_column_ready = True

    async def get(
        self, *, owner_id: UUID, media_id: UUID
    ) -> dict[str, Any] | None:
        result = await self.session.execute(
            text(
                "SELECT * FROM public.kemet_media_files "
                "WHERE id = :id AND owner_id = :owner_id"
            ),
            {"id": media_id, "owner_id": owner_id},
        )
        row = result.mappings().first()
        return dict(row) if row else None

    async def read(
        self, *, owner_id: UUID, media_id: UUID, expected_sha256: str | None
    ) -> tuple[dict[str, Any], bytes]:
        """Bytes for sending. Fails if the file changed since approval."""
        record = await self.get(owner_id=owner_id, media_id=media_id)
        if record is None:
            raise MediaError("The attached file no longer exists.")
        await self._ensure_bytes_column()
        path = media_directory(self.data_dir) / record["storage_name"]
        stored = record.get("data")
        if path.exists():
            # الملف على القرص لسه هو المرجع لو موجود: تبديله بعد الموافقة
            # لازم يتمسك. (١٨ ديسمبر ٢٠٢٦)
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != record["sha256"]:
                raise MediaError("The attached file changed after approval.")
            if len(data) <= MAX_DB_BYTES:
                # ترحيل كسول: الملف اللي لسه على القرص بيتحفظ في القاعدة
                # عشان مايضيعش مع أول نشر. (١٨ ديسمبر ٢٠٢٦)
                await self.session.execute(
                    text(
                        "UPDATE public.kemet_media_files SET data = :d "
                        "WHERE id = :i"
                    ),
                    {"d": data, "i": record["id"]},
                )
                await self.session.commit()
        elif isinstance(stored, (bytes, bytearray, memoryview)):
            data = bytes(stored)
        else:
            raise MediaError("The attached file is missing from storage.")
        actual = hashlib.sha256(data).hexdigest()
        if actual != record["sha256"] or (
            expected_sha256 and actual != expected_sha256
        ):
            raise MediaError("The attached file changed after approval.")
        return record, data


def media_payload(record: dict[str, Any], caption: str | None) -> dict[str, Any]:
    """The outbox payload for a draft that carries this file."""
    payload: dict[str, Any] = {
        "media_id": str(record["id"]),
        "sha256": record["sha256"],
        "filename": record["filename"],
        "mime_type": record["mime_type"],
        "byte_size": record["byte_size"],
    }
    if caption and caption.strip():
        payload["caption"] = caption.strip()[:1000]
    return payload
