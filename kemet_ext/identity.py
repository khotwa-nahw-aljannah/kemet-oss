"""One person, three channels: resolve every message to one canonical id.

Telegram gives a numeric user id, WhatsApp gives a phone-based wa_id, the app
gives its own user id. Memory must never see the channel, and a username or a
display name must never be a key. Linking two channels is a disclosure of its
own, so it only happens on an explicit confirmation.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

CHANNELS = ("telegram", "whatsapp", "app")
_DIGITS = re.compile(r"^\+?\d{6,20}$")


class IdentityError(ValueError):
    pass


def normalise_id(channel: str, channel_id: str) -> str:
    """شكل واحد للمعرّف: `+20 100-123 4567` و`+201001234567` شخص واحد مش اتنين."""
    raw = (channel_id or "").strip()
    if channel != "app":
        raw = raw.replace(" ", "").replace("-", "").replace("_", "")
    if not raw:
        raise IdentityError("معرّف القناة فاضي")
    return raw


def check_shape(channel: str, channel_id: str) -> str:
    """الشكل المسموح: معرّف رقمي من التحديث. يوزرنيم بيترفض قبل أي حاجة."""
    if channel not in CHANNELS:
        raise IdentityError(f"قناة مش معروفة: {channel}")
    cleaned = normalise_id(channel, channel_id)
    if cleaned.startswith("@") or not _DIGITS.match(cleaned) and channel != "app":
        raise IdentityError("المفتاح لازم يكون المعرّف الرقمي من التحديث، مش يوزرنيم")
    return cleaned


def person_id_for(channel: str, channel_id: str) -> str:
    """معرّف ثابت من القناة ومعرّفها — نفس الشخص بيفضل نفسه بعد أي إعادة تشغيل."""
    raw = f"{channel}:{check_shape(channel, channel_id)}"
    return "person-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def allowed_ids_for(pairs) -> tuple[str, ...]:
    """قايمة السماح بتتبني من أرقام القنوات، مش من معرّفات عشوائية."""
    return tuple(person_id_for(channel, channel_id) for channel, channel_id in pairs)


@dataclass(frozen=True)
class Identity:
    person_id: str
    channel: str
    channel_id: str


class IdentityMap:
    def __init__(self) -> None:
        self._by_channel: dict[tuple[str, str], str] = {}
        self._by_person: dict[str, set[tuple[str, str]]] = {}

    def _check(self, channel: str, channel_id: str) -> None:
        check_shape(channel, channel_id)

    def resolve(self, channel: str, channel_id: str) -> Identity:
        """Who is this? A new channel id gets its own person, never a guess."""
        self._check(channel, channel_id)
        channel_id = normalise_id(channel, channel_id)
        key = (channel, channel_id)
        person = self._by_channel.get(key)
        if person is None:
            person = person_id_for(channel, channel_id)
            self._by_channel[key] = person
            self._by_person[person] = {key}
        return Identity(person, channel, channel_id)

    def link(self, person_id: str, channel: str, channel_id: str, *, confirmed: bool) -> Identity:
        """Join a second channel to an existing person. Needs an explicit yes."""
        self._check(channel, channel_id)
        channel_id = normalise_id(channel, channel_id)
        if not confirmed:
            raise IdentityError("ربط قناتين كشف، ومحتاج تأكيد صريح")
        if person_id not in self._by_person:
            raise IdentityError("الشخص مش موجود")
        key = (channel, channel_id)
        owner = self._by_channel.get(key)
        if owner and owner != person_id:
            raise IdentityError("المعرّف ده مربوط بشخص تاني")
        self._by_channel[key] = person_id
        self._by_person[person_id].add(key)
        return Identity(person_id, channel, channel_id)

    def channels_of(self, person_id: str) -> list[str]:
        return sorted(ch for ch, _ in self._by_person.get(person_id, set()))
