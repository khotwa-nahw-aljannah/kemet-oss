"""صندوق الخزنة على السيرفر: تخزين ومشاهدة، مش فك.

السيرفر بيشيل صندوق مشفّر على جهاز صاحب الحساب بمفتاح مشتق من عبارة استرداد
بيعرفها هو بس. المفتاح مش في قاعدة البيانات، ولا في متغيرات البيئة، ولا في
الكود — فالسيرفر مش قادر يقرا اللي جوه.

عشان ده يفضل صحيح، الملف ده **مالوش أي مسار فك تشفير**: مفيش `open_sealed`،
مفيش `derive_key`، ومفيش مفتاح بيتقرا من البيئة. الفحص اللي بيعمله على
الصندوق شكلي بس (شكل الهيدر، إن الحمولة مش نص مقروء، حجم، رقم نسخة)،
والفحص ده مقصود: صندوق نص مقروء بيتبعت بالغلط بيترفض بدل ما يتخزن.

الحد اللي لازم يتقال: التشفير ده بيحمي **التخزين** على السيرفر. وقت ما الجهاز
يبعت سؤال، اللي بيتبعت للموديل هو اللي الجهاز فكّه للدور ده بس.
"""

from __future__ import annotations

import base64
import binascii
import json
from typing import Any

# سقف الصندوق: نفس سقف الخزنة على الجهاز (٨ ميجا) بعد ترميز base64 + هيدر.
MAX_BOX_CHARS = 12 * 1024 * 1024


class BoxError(ValueError):
    """صندوق مرفوض: مش مشفّر، أكبر من السقف، أو نسخة أقدم من المحفوظة."""


def _decode(blob: str) -> bytes:
    try:
        return base64.b64decode(str(blob or "").encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError, ValueError) as exc:
        raise BoxError("الصندوق مش base64 صالح") from exc


def header_of(blob: str) -> dict[str, Any]:
    """هيدر الصندوق (رقم النسخة، الملح، إعدادات الاشتقاق). من غير أي فك."""
    raw = _decode(blob)
    try:
        head, payload = raw.split(b"\n", 1)
        meta = json.loads(head.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise BoxError("الصندوق مش بالشكل المتوقع (هيدر + حمولة)") from exc
    if not isinstance(meta, dict) or "salt" not in meta:
        raise BoxError("هيدر الصندوق ناقص")
    if not payload.strip():
        raise BoxError("الصندوق فاضي")
    return meta


def looks_sealed(blob: str) -> bool:
    """الصندوق مشفّر فعلًا؟ الحمولة لازم تكون بايتات عشوائية، مش نص.

    خزنة كيميت بتختم الحمولة بـChaCha20-Poly1305، فالبايتات الناتجة مش UTF-8
    صالح في الغالب الساحق. صندوق حمولته نص مقروء معناه إن اللي بعته نسى
    يشفّر (أو بعت السجلات زي ما هي) — بنرفضه بدل ما نخزنه ونقول إنه مشفّر.
    """
    raw = _decode(blob)
    try:
        _, payload = raw.split(b"\n", 1)
    except ValueError:
        return False
    sealed = base64.b64decode(payload, validate=True)
    if len(sealed) < 24:
        return False
    try:
        sealed.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def check(blob: str) -> dict[str, Any]:
    """كل الفحوص قبل التخزين. بترجّع الهيدر، أو بترفض بسبب واضح."""
    text = str(blob or "").strip()
    if not text:
        raise BoxError("مفيش صندوق")
    if len(text) > MAX_BOX_CHARS:
        raise BoxError(f"الصندوق أكبر من {MAX_BOX_CHARS} حرف")
    meta = header_of(text)
    if not looks_sealed(text):
        raise BoxError("الصندوق ده مش مشفّر — السيرفر بيخزّن صناديق مقفولة بس")
    try:
        generation = int(meta.get("gen", 0))
    except (TypeError, ValueError) as exc:
        raise BoxError("رقم نسخة الصندوق مش صالح") from exc
    return {"generation": generation, "salt_present": bool(meta.get("salt")),
            "kdf": (meta.get("kdf") or {}).get("name", ""), "chars": len(text)}


async def put_box(
    session, owner_id: Any, blob: str, *, generation: int | None = None
) -> dict[str, Any]:
    """بيخزّن صندوق الجهاز. النسخة الأقدم من المحفوظة بتترفض (rollback)."""
    from sqlalchemy import text

    info = check(blob)
    new_generation = info["generation"] if generation is None else int(generation)
    if new_generation < info["generation"]:
        raise BoxError("رقم النسخة اللي في الهيدر أكبر من اللي اتبعت — راجع الجهاز")

    row = (
        await session.execute(
            text(
                "SELECT generation FROM public.kemet_vault_boxes "
                "WHERE owner_id = :owner"
            ),
            {"owner": owner_id},
        )
    ).first()
    if row is not None and int(row[0]) > new_generation:
        # نفس حماية الخزنة على الجهاز: نسخة قديمة بترجع الصندوق لورا،
        # فبترفض. الرجوع للخلف بيضيّع آخر حاجة اتكتبت.
        raise BoxError(
            "الصندوق ده أقدم من المحفوظ — مش هكتب فوق نسخة أحدث"
        )

    await session.execute(
        text(
            "INSERT INTO public.kemet_vault_boxes (owner_id, generation, blob) "
            "VALUES (:owner, :generation, :blob) "
            "ON CONFLICT (owner_id) DO UPDATE SET "
            "generation = EXCLUDED.generation, blob = EXCLUDED.blob, "
            "updated_at = now()"
        ),
        {"owner": owner_id, "generation": new_generation, "blob": str(blob).strip()},
    )
    await session.commit()
    return {"generation": new_generation, "chars": info["chars"]}


async def get_box(session, owner_id: Any) -> dict[str, Any] | None:
    """الصندوق زي ما هو — السيرفر مايعرفش اللي جواه."""
    from sqlalchemy import text

    row = (
        await session.execute(
            text(
                "SELECT generation, blob, updated_at FROM public.kemet_vault_boxes "
                "WHERE owner_id = :owner"
            ),
            {"owner": owner_id},
        )
    ).mappings().first()
    if row is None:
        return None
    return {
        "generation": int(row["generation"]),
        "blob": row["blob"],
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
    }


def limits() -> dict[str, str]:
    """الحدود بصراحة، لكل حد جانبه اللي بيتحمله."""
    return {
        "key": "المفتاح مشتق من عبارة استرداد على جهازك، ومش موجود على السيرفر.",
        "server": "السيرفر بيشيل صندوق مقفول؛ مفيش في الكود مسار فك ليه.",
        "devices": "كل جهاز بيفتح نفس الصندوق بنفس العبارة، فالمحتوى واحد عليهم.",
        "lost_passphrase": "لو ضاعت العبارة، المحتوى مفيش طريقة ترجعه — "
                           "ده تمن إن السيرفر مش قادر يقراه.",
        "provider": "اللي بيتبعت للموديل وقت السؤال بس، من الجهاز، مش الصندوق كله.",
    }
