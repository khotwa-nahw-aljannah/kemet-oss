"""شخص واحد على أكتر من قناة: ربط موثّق، ومفتاح ذاكرة واحد.

القاعدة الافتراضية: كل (قناة، معرّف) شخص لوحده. ده مش كسل — ده أمان:
نفس الرقم على تيليجرام وواتساب مش دليل إنه نفس الشخص، ولو ربطنا بالتشابه
أي حد عنده رقم يشبه رقم حد تاني يشوف ذاكرته.

الربط بيحصل بدليل: كود بيتولد على قناة الشخص بيعرفها، وبيتكتب على القناة
التانية. اللي بيكتب الكود على القناتين هو اللي شايل الاتنين.

بعد الربط، مفتاح الذاكرة بيبقى واحد للشخص (`memory_key`) بدل مفتاح لكل قناة،
فالسؤال على واتساب والرد على تيليجرام بيقروا نفس الذاكرة.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

CODE_TTL_MINUTES = 10
MAX_ATTEMPTS = 5
SALT_ENV = "KEMET_STUDENT_KEY_SALT"
CHANNELS = ("whatsapp", "telegram", "app")


class LinkError(ValueError):
    """رفض مقصود: كود غلط، منتهي، محروق، أو معرّف مربوط بشخص تاني.

    بيورّث ValueError عن قصد: `student_key` بترمي ValueError على قناة مش
    معروفة من قبل الربط، والكود اللي بيعتمد على ده مايتغيرش.
    """


def _salt() -> str:
    return os.environ.get(SALT_ENV, "")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def handle_digest(channel: str, handle: str) -> str:
    """بصمة (قناة، معرّف) — نفس الصيغة اللي `student_memory.student_key` بتستخدمها.

    المعرّف نفسه مايتخزنش في جدول الربط: البصمة بتكفي للمطابقة، وتسريب
    الجدول مايسرّبش أرقام حد.
    """
    channel = str(channel or "").strip().lower()
    handle = str(handle or "").strip()
    if channel not in CHANNELS:
        raise LinkError(f"قناة مش معروفة: {channel!r}")
    if not handle:
        raise LinkError("معرّف فاضي مش شخص")
    digest = hashlib.sha256(f"{_salt()}:{channel}:{handle}".encode("utf-8"))
    return digest.hexdigest()[:32]


def memory_key(person_id: Any) -> str:
    """مفتاح ذاكرة واحد للشخص، مش للقناة.

    بيبدأ بـ`p:` عشان مايتلخبطش مع مفاتيح القنوات القديمة (٣٢ حرف hex)،
    فصفوف الذاكرة القديمة تفضل مقروءة زي ما هي.
    """
    body = str(person_id or "").strip()
    if not body:
        raise LinkError("مفتاح ذاكرة محتاج شخص")
    return "p:" + hashlib.sha256(f"{_salt()}:person:{body}".encode("utf-8")).hexdigest()[:32]


def _code_hash(code: str) -> str:
    return hashlib.sha256(f"{_salt()}:code:{str(code or '').strip()}".encode("utf-8")).hexdigest()


async def person_for(session, owner_id: Any, channel: str, handle: str) -> str | None:
    """الشخص اللي (القناة، المعرّف) ده مربوط بيه، أو None لو لسه لوحده."""
    from sqlalchemy import text

    digest = handle_digest(channel, handle)
    row = (
        await session.execute(
            text(
                "SELECT person_id FROM public.kemet_person_links "
                "WHERE owner_id = :owner AND channel = :channel "
                "  AND handle_digest = :digest"
            ),
            {"owner": owner_id, "channel": str(channel).lower(), "digest": digest},
        )
    ).first()
    return str(row[0]) if row else None


async def memory_scope(
    session, owner_id: Any, channel: str, handle: str
) -> dict[str, Any]:
    """مفتاح الذاكرة اللي بيتقرا ويتكتب بيه للشخص ده على القناة دي.

    مربوط؟ مفتاح الشخص (نفس المفتاح من أي قناة تانية). مش مربوط؟ مفتاح
    القناة لوحده — نفس سلوك ما قبل الربط بالحرف.
    """
    person_id = await person_for(session, owner_id, channel, handle)
    if person_id:
        return {"person_id": person_id, "key": memory_key(person_id), "linked": True}
    from app.student_memory import student_key

    return {"person_id": None, "key": student_key(channel, handle), "linked": False}


async def link(
    session,
    owner_id: Any,
    person_id: Any,
    channel: str,
    handle: str,
    *,
    verified_via: str = "code",
) -> str:
    """بيربط (قناة، معرّف) بشخص. المعرّف المربوط بشخص تاني مايتنقلش."""
    from sqlalchemy import text

    digest = handle_digest(channel, handle)
    existing = (
        await session.execute(
            text(
                "SELECT person_id FROM public.kemet_person_links "
                "WHERE owner_id = :owner AND channel = :channel "
                "  AND handle_digest = :digest"
            ),
            {"owner": owner_id, "channel": str(channel).lower(), "digest": digest},
        )
    ).first()
    if existing is not None:
        if str(existing[0]) != str(person_id):
            raise LinkError(
                "المعرّف ده مربوط بشخص تاني — إعادة الربط بتفتح باب اختلاط بيانات شخصين"
            )
        await session.execute(
            text(
                "UPDATE public.kemet_person_links SET updated_at = now() "
                "WHERE owner_id = :owner AND channel = :channel "
                "  AND handle_digest = :digest"
            ),
            {"owner": owner_id, "channel": str(channel).lower(), "digest": digest},
        )
        return str(person_id)

    await session.execute(
        text(
            "INSERT INTO public.kemet_person_links "
            "(id, owner_id, person_id, channel, handle_digest, verified_via) "
            "VALUES (:id, :owner, :person, :channel, :digest, :via)"
        ),
        {
            "id": uuid4(),
            "owner": owner_id,
            "person": person_id,
            "channel": str(channel).lower(),
            "digest": digest,
            "via": str(verified_via or "code")[:32],
        },
    )
    return str(person_id)


async def _ensure_link_row(
    session, owner_id: Any, person_id: Any, channel: str, digest: str
) -> None:
    """صف ربط لبصمة معروفة. بصمة مربوطة بشخص تاني مايتنقلش."""
    from sqlalchemy import text

    existing = (
        await session.execute(
            text(
                "SELECT person_id FROM public.kemet_person_links "
                "WHERE owner_id = :owner AND channel = :channel "
                "  AND handle_digest = :digest"
            ),
            {"owner": owner_id, "channel": channel, "digest": digest},
        )
    ).first()
    if existing is not None:
        if str(existing[0]) != str(person_id):
            raise LinkError(
                "المعرّف ده مربوط بشخص تاني — إعادة الربط بتفتح باب اختلاط بيانات شخصين"
            )
        await session.execute(
            text(
                "UPDATE public.kemet_person_links SET updated_at = now() "
                "WHERE owner_id = :owner AND channel = :channel "
                "  AND handle_digest = :digest"
            ),
            {"owner": owner_id, "channel": channel, "digest": digest},
        )
        return
    await session.execute(
        text(
            "INSERT INTO public.kemet_person_links "
            "(id, owner_id, person_id, channel, handle_digest, verified_via) "
            "VALUES (:id, :owner, :person, :channel, :digest, 'code')"
        ),
        {
            "id": uuid4(),
            "owner": owner_id,
            "person": person_id,
            "channel": channel,
            "digest": digest,
        },
    )


async def start_link(
    session, owner_id: Any, person_id: Any, channel: str, handle: str
) -> dict[str, Any]:
    """كود ربط بيتقال على القناة اللي هو شايفها، ويتكتب على القناة التانية."""
    from sqlalchemy import text

    handle_digest(channel, handle)  # فحص الشكل قبل أي كتابة
    code = secrets.token_hex(4)     # ٨ حروف hex = ٤.٣ مليار احتمال
    expires = _now() + timedelta(minutes=CODE_TTL_MINUTES)
    await session.execute(
        text(
            "INSERT INTO public.kemet_person_link_codes "
            "(id, owner_id, person_id, code_hash, channel, handle_digest, expires_at) "
            "VALUES (:id, :owner, :person, :hash, :channel, :digest, :expires)"
        ),
        {
            "id": uuid4(),
            "owner": owner_id,
            "person": person_id,
            "hash": _code_hash(code),
            "channel": str(channel).lower(),
            "digest": handle_digest(channel, handle),
            "expires": expires,
        },
    )
    await session.commit()
    return {
        "code": code,
        "expires_at": expires.isoformat(),
        "channel": str(channel).lower(),
    }


async def confirm_link(
    session, owner_id: Any, code: str, channel: str, handle: str
) -> dict[str, Any]:
    """تأكيد الربط بكود اتقال على قناة، واتكتب هنا على القناة التانية."""
    from sqlalchemy import text

    digest = handle_digest(channel, handle)
    if not str(code or "").strip():
        raise LinkError("محتاج الكود اللي اتبعت على القناة التانية")

    row = (
        await session.execute(
            text(
                "SELECT id, person_id, channel, handle_digest, attempts, used_at, "
                "       expires_at FROM public.kemet_person_link_codes "
                "WHERE owner_id = :owner AND code_hash = :hash "
                "  AND used_at IS NULL AND expires_at > :now"
            ),
            {"owner": owner_id, "hash": _code_hash(code), "now": _now()},
        )
    ).mappings().first()

    if row is None:
        # كود مش معروف. بنزوّد المحاولات على الأكواد المفتوحة عشان التخمين
        # مايفضلش مفتوح للأبد؛ ٥ محاولات غلط بتحرق الكود والراجل بيبتدي من جديد.
        await session.execute(
            text(
                "UPDATE public.kemet_person_link_codes SET attempts = attempts + 1 "
                "WHERE owner_id = :owner AND used_at IS NULL AND expires_at > :now"
            ),
            {"owner": owner_id, "now": _now()},
        )
        await session.commit()
        raise LinkError("الكود مش صالح أو انتهى — اطلب كود جديد")

    if int(row["attempts"] or 0) >= MAX_ATTEMPTS:
        raise LinkError("الكود اتجرب غلط كتير — اطلب كود جديد")
    if str(row["channel"]) == str(channel).lower():
        # الكود بيتقال على قناة ويتكتب على قناة تانية. كتابته على نفس القناة
        # مش دليل على حاجة، فهو مش ربط.
        raise LinkError("الكود ده لازم يتكتب على قناة تانية غير اللي اتبعت عليها")

    person_id = str(row["person_id"])
    # القناة الأولى بتتربط بنفس الشخص كمان: الكود نفسه هو الدليل إنهم واحد.
    # بنكتب صفها ببصمتها المحفوظة (الهاندل الأصلي مش موجود هنا، ومش محتاجينه).
    await _ensure_link_row(
        session, owner_id, person_id, str(row["channel"]), str(row["handle_digest"])
    )
    await link(session, owner_id, person_id, channel, handle)
    await session.execute(
        text(
            "UPDATE public.kemet_person_link_codes SET used_at = :now WHERE id = :id"
        ),
        {"now": _now(), "id": row["id"]},
    )
    await session.commit()
    return {"person_id": person_id, "channels": sorted({str(row["channel"]), str(channel).lower()})}


async def unlink(session, owner_id: Any, channel: str, handle: str) -> bool:
    """فك الربط: القناة ترجع شخص لوحدها وذاكرتها تفضل زي ما هي."""
    from sqlalchemy import text

    digest = handle_digest(channel, handle)
    result = await session.execute(
        text(
            "DELETE FROM public.kemet_person_links "
            "WHERE owner_id = :owner AND channel = :channel AND handle_digest = :digest"
        ),
        {"owner": owner_id, "channel": str(channel).lower(), "digest": digest},
    )
    await session.commit()
    return bool(result.rowcount)


async def channels_of(session, owner_id: Any, person_id: Any) -> list[str]:
    """قنوات الشخص المربوطة — للعرض والتشخيص، مش للقراءة."""
    from sqlalchemy import text

    rows = (
        await session.execute(
            text(
                "SELECT channel FROM public.kemet_person_links "
                "WHERE owner_id = :owner AND person_id = :person ORDER BY channel"
            ),
            {"owner": owner_id, "person": person_id},
        )
    ).all()
    return [str(row[0]) for row in rows]
