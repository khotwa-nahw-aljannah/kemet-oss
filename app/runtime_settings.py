"""إعدادات وقت التشغيل: مفاتيح المزوّدين تتثبت على نسخة شغالة من غير نشر.

المشكلة العملية: مفتاح زي Tavily لازم يتحط في الخدمة اللايف، ومفيش حد عنده
لوحة Railway ولا CLI، وممنوع المفتاح يظهر في الكود أو في رسالة شات.

الحل: جدول `kemet_runtime_settings` بيتقرا منه التطبيق وقت التشغيل، والقيمة
متشفّرة بـ`app/secret_box` (نفس مفتاح تشفير الإعدادات الموجود). متغير البيئة
لو موجود **بيغلب** الجدول، فالسلوك القديم مايتغيّرش.

القراءة من كاش في الذاكرة بـTTL قصير، عشان مسار الرد مايعملش استعلام لكل
رسالة، وتغيير المفتاح يبان خلال ثواني من غير إعادة تشغيل.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Any

logger = logging.getLogger(__name__)

TABLE = "public.kemet_runtime_settings"
CACHE_TTL_SECONDS = 30.0
# القراءة للصفحة التشغيلية ليها سقف: الصفحة ماتعلّقش الطلب لو القاعدة اتحبست.
REFRESH_TIMEOUT_SECONDS = 5.0

# الجدول بيتعمل مرة واحدة في العملية. ١٨ ديسمبر ٢٠٢٦ — كان `CREATE TABLE IF
# NOT EXISTS` بيتنفّذ مع كل قراءة، وDDL بيطلب قفل حصري: صفحة كانت بتتفتح
# وتفضل ماسكة الطلب أكتر من ٣٠ ثانية مستنية القفل.
_TABLE_READY = False

# المفاتيح المسموحة: اسم منطقي → متغير البيئة اللي بيغلب.
KNOWN = {
    "tavily_api_key": "KEMET_TAVILY_API_KEY",
    "serper_api_key": "KEMET_SERPER_API_KEY",
    "gemini_api_key": "KEMET_GEMINI_API_KEY",
    "groq_api_key": "KEMET_GROQ_API_KEY",
    "stt_api_key": "KEMET_STT_API_KEY",
}

_cache: dict[str, str] = {}
_loaded_at = 0.0


def env_override(key: str) -> str:
    name = KNOWN.get(key, "")
    if not name:
        return ""
    return str(os.environ.get(name, "") or "").strip()


def _crypto() -> tuple[str, str]:
    from app.config import settings

    return (str(getattr(settings, "data_dir", "./data") or "./data"),
            str(getattr(settings, "settings_secret", "") or ""))


def encrypt_value(value: str) -> str:
    from app import secret_box

    data_dir, secret = _crypto()
    return secret_box.encrypt(value, data_dir=data_dir, secret=secret)


def decrypt_value(token: str) -> str:
    from app import secret_box

    data_dir, secret = _crypto()
    return secret_box.decrypt(token, data_dir=data_dir, secret=secret)


async def ensure_table(session: Any) -> None:
    global _TABLE_READY
    if _TABLE_READY:
        return
    from sqlalchemy import text

    # قفل مستني مالوش لازمة كان بيخلّي الحفظ يتعلّق بدل ما يرجّع خطأ.
    # (١٨ ديسمبر ٢٠٢٦)
    await session.execute(text("SET LOCAL lock_timeout = '3s'"))
    await session.execute(text("SET LOCAL statement_timeout = '8s'"))
    await session.execute(text(
        f"CREATE TABLE IF NOT EXISTS {TABLE} ("
        " key text PRIMARY KEY,"
        " value_enc text NOT NULL,"
        " updated_at timestamptz NOT NULL DEFAULT now())"
    ))
    _TABLE_READY = True


async def set_value(session: Any, key: str, value: str) -> None:
    """تخزين مفتاح متشفّر. القيمة الخام ماتتكتبش في أي مكان نصي."""
    from sqlalchemy import text

    name = str(key or "").strip()
    if name not in KNOWN:
        raise ValueError(f"مفتاح غير معروف: {name}")
    raw = str(value or "").strip()
    if not raw:
        raise ValueError("قيمة فاضية")
    await ensure_table(session)
    await session.execute(
        text(
            f"INSERT INTO {TABLE} (key, value_enc, updated_at) "
            "VALUES (:k, :v, now()) "
            "ON CONFLICT (key) DO UPDATE SET value_enc = :v, updated_at = now()"
        ),
        {"k": name, "v": encrypt_value(raw)},
    )
    _cache[name] = raw
    globals()["_loaded_at"] = time.monotonic()


async def delete_value(session: Any, key: str) -> bool:
    from sqlalchemy import text

    await ensure_table(session)
    result = await session.execute(
        text(f"DELETE FROM {TABLE} WHERE key = :k"), {"k": str(key)})
    _cache.pop(str(key), None)
    return bool(result.rowcount)


async def refresh(session: Any | None = None) -> dict[str, str]:
    """إعادة تحميل الكاش من الجدول (المتغيرات البيئية بتغلب عند القراءة)."""
    from sqlalchemy import text

    global _loaded_at
    owned = session is None
    if owned:
        from app.db import SessionFactory

        async with SessionFactory() as new_session:
            return await refresh(new_session)
    try:
        async def _load() -> list:
            await ensure_table(session)
            return (await session.execute(
                text(f"SELECT key, value_enc FROM {TABLE}"))).all()

        rows = await asyncio.wait_for(_load(), timeout=REFRESH_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        logger.warning("runtime settings read timed out; serving the cache")
        return dict(_cache)
    except Exception:  # noqa: BLE001 — قاعدة واقعة ماتكسرش الرد
        logger.warning("runtime settings unreadable", exc_info=True)
        _loaded_at = time.monotonic()
        return dict(_cache)
    loaded: dict[str, str] = {}
    for key, token in rows:
        try:
            loaded[str(key)] = decrypt_value(str(token))
        except Exception:  # noqa: BLE001 — مفتاح تشفير اتغير: نتجاهل الصف
            logger.warning("runtime setting %s could not be decrypted", key)
    _cache.clear()
    _cache.update(loaded)
    _loaded_at = time.monotonic()
    return dict(_cache)


def cached(key: str) -> str:
    return str(_cache.get(key) or "")


def stale() -> bool:
    return (time.monotonic() - _loaded_at) > CACHE_TTL_SECONDS


async def value(key: str, *, session: Any | None = None) -> str:
    """القيمة الفعّالة: متغير البيئة لو موجود، وإلا الجدول (من الكاش)."""
    override = env_override(key)
    if override:
        return override
    if session is not None and stale():
        await refresh(session)
    return cached(key)


def clear_cache() -> None:
    global _loaded_at, _TABLE_READY
    _cache.clear()
    _loaded_at = 0.0
    # السويت بتفتح schema جديد لكل اختبار: لازم نتأكد من الجدول من أول جديد.
    _TABLE_READY = False


def status() -> dict[str, Any]:
    """حالة مختصرة للعرض: موجود ولا لأ، ومنين — من غير أي قيمة."""
    return {
        "keys": {
            key: {
                "env": bool(env_override(key)),
                "stored": bool(cached(key)),
                "effective": bool(env_override(key) or cached(key)),
            }
            for key in KNOWN
        },
        "cached": len(_cache),
    }
