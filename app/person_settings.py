"""إعدادات الشخص في Postgres — الثيم واللغة والأسلوب.

كانت في ملف SQLite على قرص الحاوية، والقرص ده بيتمسح مع كل deploy، فالاختيار
كان بيرجع للافتراضي كل مرة. Postgres هو اللي عليه volume، فالتخزين هناك.

ملف SQLite فضل كخيار أخير بس: لو قاعدة البيانات نفسها مش متاحة، الشاشة تفضل
شغالة بدل ما توقع. الحالة دي بتتسجل في اللوج كتحذير واضح.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import text

from kemet_ext import appearance, i18n
from kemet_ext import settings as person_settings

logger = logging.getLogger(__name__)

COLUMNS = "language, palette, mode, pinned, last_language, style"


@dataclass(frozen=True)
class PersonChoice:
    """الاختيارات المحفوظة، بعد التأكد إن كل قيمة معروفة."""

    language: str = i18n.DEFAULT_LANGUAGE
    palette: str = appearance.DEFAULT_PALETTE
    mode: str = appearance.DEFAULT_MODE
    pinned: bool = False
    last_language: str = ""
    style: str = person_settings.DEFAULT_STYLE

    @property
    def theme(self) -> str:
        return appearance.theme_key(self.palette, self.mode)


def _clean(row: dict[str, Any] | None) -> PersonChoice:
    if not row:
        return PersonChoice()
    language = row.get("language") if i18n.is_known(row.get("language") or "") else i18n.DEFAULT_LANGUAGE
    palette = row.get("palette") if row.get("palette") in appearance.PALETTES else appearance.DEFAULT_PALETTE
    mode = row.get("mode") if row.get("mode") in appearance.MODES else appearance.DEFAULT_MODE
    style = row.get("style") if row.get("style") in person_settings.STYLES else person_settings.DEFAULT_STYLE
    last = row.get("last_language") if i18n.is_known(row.get("last_language") or "") else ""
    return PersonChoice(language=language, palette=palette, mode=mode,
                        pinned=bool(row.get("pinned")), last_language=last,
                        style=style)


async def load(session: Any, owner_id: UUID | str) -> PersonChoice:
    """اختيارات صاحب الحساب، أو الافتراضي لو لسه مفيش سطر."""
    result = await session.execute(
        text(f"SELECT {COLUMNS} FROM public.kemet_person_settings WHERE owner_id = :o"),
        {"o": str(owner_id)},
    )
    row = result.mappings().first()
    return _clean(dict(row) if row else None)


async def _upsert(session: Any, owner_id: UUID | str, choice: PersonChoice) -> PersonChoice:
    await session.execute(
        text(
            """
            INSERT INTO public.kemet_person_settings
                (owner_id, language, palette, mode, pinned, last_language, style)
            VALUES (:o, :language, :palette, :mode, :pinned, :last_language, :style)
            ON CONFLICT (owner_id) DO UPDATE
            SET language = EXCLUDED.language,
                palette = EXCLUDED.palette,
                mode = EXCLUDED.mode,
                pinned = EXCLUDED.pinned,
                last_language = EXCLUDED.last_language,
                style = EXCLUDED.style,
                updated_at = now()
            """
        ),
        {
            "o": str(owner_id),
            "language": choice.language,
            "palette": choice.palette,
            "mode": choice.mode,
            "pinned": choice.pinned,
            "last_language": choice.last_language,
            "style": choice.style,
        },
    )
    return choice


async def set_style(session: Any, owner_id: UUID | str, style: str) -> PersonChoice:
    chosen = (style or "").strip().lower()
    if chosen not in person_settings.STYLES:
        raise person_settings.SettingsError(
            "أسلوب غير معروف. المتاح: " + ", ".join(person_settings.STYLES))
    current = await load(session, owner_id)
    return await _upsert(session, owner_id,
                         PersonChoice(**{**current.__dict__, "style": chosen}))


async def set_appearance(session: Any, owner_id: UUID | str, *,
                         palette: str | None = None,
                         mode: str | None = None) -> PersonChoice:
    current = await load(session, owner_id)
    chosen_palette = (palette or current.palette).strip().lower()
    chosen_mode = (mode or current.mode).strip().lower()
    if chosen_palette not in appearance.PALETTES:
        raise person_settings.SettingsError(
            "ثيم غير معروف. المتاح: " + ", ".join(sorted(appearance.PALETTES)))
    if chosen_mode not in appearance.MODES:
        raise person_settings.SettingsError(
            "وضع غير معروف. المتاح: " + ", ".join(sorted(appearance.MODES)))
    return await _upsert(session, owner_id, PersonChoice(
        **{**current.__dict__, "palette": chosen_palette, "mode": chosen_mode}))


def _disk_fallback() -> Any:
    """آخر حل: ملف على القرص. القرص ده مؤقت، فاللي بيتحفظ فيه بيضيع مع deploy."""
    logger.warning(
        "إعدادات الشخص: قاعدة البيانات مش متاحة، بنقرا من ملف على القرص "
        "(مؤقت — بيتمسح مع كل deploy)."
    )
    from app.api import _settings_store

    return _settings_store()


async def load_with_fallback(session: Any, owner_id: UUID | str) -> PersonChoice:
    try:
        return await load(session, owner_id)
    except Exception as exc:  # noqa: BLE001 — الشاشة ماتقعش
        logger.warning(
            "قراءة الإعدادات من Postgres فشلت (%s) — بنقرأ من القرص مؤقتاً لحد ما الهجرة تخلص",
            type(exc).__name__,
        )
        try:
            stored = _disk_fallback().get(str(owner_id))
            return PersonChoice(language=stored.language, palette=stored.palette,
                                mode=stored.mode, pinned=stored.pinned,
                                last_language=stored.last_language,
                                style=stored.style)
        except Exception:  # noqa: BLE001
            return PersonChoice()
