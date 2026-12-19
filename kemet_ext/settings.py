"""إعدادات كل شخص: اللغة والمظهر، محفوظة وبتفضل بعد القفل.

الإعداد مش سر، بس مفيش سبب إنه يبقى مقروء على القرص من أي حد: الملف ٠٦٠٠،
والكتابة تحت قفل، والقراءة بترجع الافتراضي لو القيمة القديمة بقت غير معروفة.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from dataclasses import dataclass

from . import appearance, i18n

# أساليب الرد المتاحة. "kemet" هو الافتراضي وبيسيب البرومبت زي ما هو،
# والباقي إضافات قصيرة في app/brain/prompts.py (STYLE_PROMPTS).
STYLES = ("kemet", "brief", "teacher")
DEFAULT_STYLE = "kemet"


class SettingsError(ValueError):
    """قيمة غير مسموحة."""


@dataclass(frozen=True)
class PersonSettings:
    person_id: str
    language: str = i18n.DEFAULT_LANGUAGE
    palette: str = appearance.DEFAULT_PALETTE
    mode: str = appearance.DEFAULT_MODE
    pinned: bool = False          # True = الشخص ثبّت لغة، False = بنكشفها من الرسالة
    last_language: str = ""       # آخر لغة اتكلم بيها (للرسايل القصيرة)
    style: str = DEFAULT_STYLE    # أسلوب الرد: kemet / brief / teacher

    @property
    def theme(self) -> str:
        return appearance.theme_key(self.palette, self.mode)

    @property
    def rtl(self) -> bool:
        return i18n.is_rtl(self.language)

    @property
    def direction(self) -> str:
        return "rtl" if self.rtl else "ltr"

    def t(self, key: str, **values) -> str:
        return i18n.translator(self.language)(key, **values)


class SettingsStore:
    def __init__(self, path: str = ":memory:") -> None:
        self.path = path
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path, check_same_thread=False, timeout=10)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA busy_timeout=5000")
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS person_settings (
                person_id TEXT PRIMARY KEY, language TEXT NOT NULL,
                palette TEXT NOT NULL, mode TEXT NOT NULL)"""
        )
        columns = {row[1] for row in self._db.execute("PRAGMA table_info(person_settings)")}
        if "pinned" not in columns:
            self._db.execute(
                "ALTER TABLE person_settings ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0")
        if "last_language" not in columns:
            self._db.execute(
                "ALTER TABLE person_settings ADD COLUMN last_language TEXT NOT NULL DEFAULT ''")
        if "style" not in columns:
            self._db.execute(
                "ALTER TABLE person_settings ADD COLUMN style TEXT NOT NULL DEFAULT '"
                + DEFAULT_STYLE + "'")
        self._db.commit()
        if path not in (":memory:", ""):
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass

    # -- قراءة -----------------------------------------------------------
    def get(self, person_id: str) -> PersonSettings:
        row = self._db.execute(
            "SELECT language, palette, mode, pinned, last_language, style"
            " FROM person_settings WHERE person_id=?", (person_id or "",)).fetchone()
        if row is None:
            return PersonSettings(person_id=person_id or "")
        language = row[0] if i18n.is_known(row[0]) else i18n.DEFAULT_LANGUAGE
        palette = row[1] if row[1] in appearance.PALETTES else appearance.DEFAULT_PALETTE
        mode = row[2] if row[2] in appearance.MODES else appearance.DEFAULT_MODE
        last = row[4] if i18n.is_known(row[4]) else ""
        style = row[5] if row[5] in STYLES else DEFAULT_STYLE
        return PersonSettings(person_id=person_id or "", language=language,
                              palette=palette, mode=mode, pinned=bool(row[3]),
                              last_language=last, style=style)

    # -- كتابة -----------------------------------------------------------
    def _save(self, settings: PersonSettings) -> PersonSettings:
        with self._lock:
            self._db.execute(
                "INSERT INTO person_settings"
                " (person_id, language, palette, mode, pinned, last_language, style)"
                " VALUES (?,?,?,?,?,?,?) ON CONFLICT(person_id) DO UPDATE SET"
                " language=excluded.language, palette=excluded.palette,"
                " mode=excluded.mode, pinned=excluded.pinned,"
                " last_language=excluded.last_language, style=excluded.style",
                (settings.person_id, settings.language, settings.palette, settings.mode,
                 int(settings.pinned), settings.last_language, settings.style))
            self._db.commit()
        return settings

    def set_language(self, person_id: str, language: str, *,
                     pinned: bool = True) -> PersonSettings:
        code = i18n.normalise_code(language) if i18n.is_valid(language) else ""
        if not code or not i18n.is_known(code):
            raise SettingsError(i18n.translator(self.get(person_id).language)(
                "unknown_language",
                options=", ".join(sorted(i18n.LANGUAGES))))
        current = self.get(person_id)
        return self._save(PersonSettings(person_id or "", code, current.palette,
                                         current.mode, pinned=pinned,
                                         last_language=code, style=current.style))

    def set_appearance(self, person_id: str, *, palette: str | None = None,
                       mode: str | None = None) -> PersonSettings:
        current = self.get(person_id)
        chosen_palette = (palette or current.palette).strip().lower()
        chosen_mode = (mode or current.mode).strip().lower()
        if chosen_palette not in appearance.PALETTES:
            raise SettingsError(current.t("unknown_theme",
                                          options=", ".join(sorted(appearance.PALETTES))))
        if chosen_mode not in appearance.MODES:
            raise SettingsError(current.t("unknown_theme", options=", ".join(appearance.MODES)))
        return self._save(PersonSettings(person_id or "", current.language,
                                         chosen_palette, chosen_mode,
                                         pinned=current.pinned,
                                         last_language=current.last_language,
                                         style=current.style))

    def language(self, person_id: str) -> str:
        """اللغة اللي الرد بيها: المثبّتة لو فيه، وإلا آخر لغة اتكلم بيها."""
        current = self.get(person_id)
        if current.pinned:
            return current.language
        return current.last_language or current.language

    def remember_spoken(self, person_id: str, language: str) -> PersonSettings:
        """آخر لغة اتكلم بيها — بترجع لغير المثبّت، ومش بتغيّر التفضيل."""
        if not i18n.is_valid(language):
            return self.get(person_id)
        current = self.get(person_id)
        return self._save(PersonSettings(person_id or "", current.language,
                                         current.palette, current.mode,
                                         pinned=current.pinned,
                                         last_language=i18n.normalise_code(language),
                                         style=current.style))

    def set_style(self, person_id: str, style: str) -> PersonSettings:
        """أسلوب الرد. القيمة اللي مش في القايمة بترجع خطأ عربي واضح."""
        chosen = (style or "").strip().lower()
        if chosen not in STYLES:
            raise SettingsError("أسلوب غير معروف. المتاح: " + ", ".join(STYLES))
        current = self.get(person_id)
        return self._save(PersonSettings(person_id or "", current.language,
                                         current.palette, current.mode,
                                         pinned=current.pinned,
                                         last_language=current.last_language,
                                         style=chosen))

    def reset(self, person_id: str) -> PersonSettings:
        with self._lock:
            self._db.execute("DELETE FROM person_settings WHERE person_id=?", (person_id or "",))
            self._db.commit()
        return self.get(person_id)
