"""The companion layer, off unless KEMET_COMPANION=on.

One module, standard library only, no network and no model call. While the
switch is off every entry point returns exactly what it was given, so the bot
behaves as it did before this file existed. While it is on, the layer does two
things and nothing else: it removes the markdown characters a messenger would
show literally, and it keeps one line of mood state per person so the reply's
tone can follow the conversation.

Every path fails open. A missing table, a dead connection or an unexpected
error leaves the reply untouched.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text

logger = logging.getLogger(__name__)

ENV_SWITCH = "KEMET_COMPANION"
ON_VALUES = {"on", "true", "1", "yes"}


# ---------------------------------------------------------------- switch

def _setting(settings: Any, name: str, default: Any = None) -> Any:
    if settings is not None:
        value = getattr(settings, name, None)
        if value not in (None, ""):
            return value
    return default


def enabled(settings: Any = None) -> bool:
    """Off by default: silence is the safe default for a live bot."""
    raw = _setting(settings, "companion", os.environ.get(ENV_SWITCH, ""))
    return str(raw or "").strip().lower() in ON_VALUES


# ------------------------------------------------------------- formatting

import re

_MARKS = ("**", "__", "`", "~~")
_SPACES = re.compile(r"[ \t]+\n")
_BLANKS = re.compile(r"\n{3,}")


def normalize(text: str) -> str:
    body = text or ""
    for mark in _MARKS:
        body = body.replace(mark, "")
    body = body.replace("## ", "").replace("# ", "")
    body = _SPACES.sub("\n", body)
    body = _BLANKS.sub("\n\n", body)
    return body.strip()

# ------------------------------------------------------------- person key

import hashlib
import re
from dataclasses import dataclass

CHANNELS = ("whatsapp", "telegram", "app")
_DIGITS = re.compile(r"^\+?\d{6,20}$")


class PersonError(ValueError):
    pass


def channel_key(channel: str, peer_id: str, *, salt: str = "") -> str:
    """The same shape as student_memory.student_key, so keys line up."""
    channel = (channel or "").strip().lower()
    peer_id = (peer_id or "").strip()
    if channel not in CHANNELS:
        raise PersonError(f"قناة مش معروفة: {channel}")
    if not peer_id:
        raise PersonError("مفيش معرّف للشخص")
    if channel != "app" and not _DIGITS.match(peer_id):
        raise PersonError("المفتاح لازم يكون المعرّف الرقمي من التحديث، مش يوزرنيم")
    return hashlib.sha256(f"{salt}:{channel}:{peer_id}".encode("utf-8")).hexdigest()[:32]


def clamp(v: float) -> float:
    return round(max(0.0, min(1.0, v)), 4)


@dataclass(frozen=True)
class State:
    valence: float = 0.6
    energy: float = 0.5
    closeness: float = 0.3
    tension: float = 0.1
    trust: float = 0.5
    updated_at: str = ""


class Relationship:
    def __init__(self, baseline: State | None = None, half_life_hours: float = 6.0) -> None:
        self.baseline = baseline or State()
        self.state = replace(self.baseline, updated_at=_now())
        self.half_life_hours = half_life_hours
        self.milestones: list[tuple[str, str]] = []

    def drift(self, now: str | None = None) -> State:
        moment = _parse(now) if now else datetime.now(timezone.utc)
        last = _parse(self.state.updated_at) if self.state.updated_at else moment
        hours = max(0.0, (moment - last).total_seconds() / 3600.0)
        keep = 0.5 ** (hours / self.half_life_hours)
        moved = {
            "valence": self.baseline.valence + (self.state.valence - self.baseline.valence) * keep,
            "energy": self.baseline.energy + (self.state.energy - self.baseline.energy) * keep,
            "tension": self.baseline.tension + (self.state.tension - self.baseline.tension) * keep,
            "closeness": self.state.closeness,
        }
        self.state = replace(self.state, **{k: clamp(v) for k, v in moved.items()},
                             updated_at=moment.isoformat(timespec="seconds"))
        return self.state

    def apply(self, kind: str, *, source_message_id: str, now: str | None = None) -> State:
        if kind not in EFFECTS:
            raise ValueError(f"نوع مش معروف: {kind}")
        if not (source_message_id or "").strip():
            raise ValueError("أي تغيير في الحالة لازم يكون له رسالة سبّبته")
        self.drift(now=now)
        effect = EFFECTS[kind]
        moved = {d: clamp(getattr(self.state, d) + effect.get(d, 0.0)) for d in DIMENSIONS}
        self.state = replace(self.state, **moved)
        if (kind, source_message_id) not in self.milestones:
            self.milestones.append((kind, source_message_id))
        return self.state


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse(text: str) -> datetime:
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)

# ---------------------------------------------------------- reading a turn

APOLOGY = ("آسف", "اسف", "معلش", "غلطي", "معلش أنا")
HOSTILE = ("غبي", "أهبل", "فاشل", "سخيف", "مش فاهم حاجة", "بتتكلم فاضي")
PERSONAL = ("أنا ", "حاسس", "تعبان", "مشكلتي", "أهلي", "خايف", "زهقان",
            "مضايق", "قلقان", "مش عارف أعمل")
WARM = ("شكرا", "شكرًا", "تسلم", "ربنا يكرمك", "جزاك الله", "تمام يا معلم")


def detect_kind(user_text: str) -> str | None:
    """Which moment this message is, or None when it is an ordinary question."""
    text = (user_text or "").strip()
    if not text:
        return None
    if any(word in text for word in APOLOGY):
        return "اعتذار"
    if any(word in text for word in HOSTILE):
        return "خناق"
    if any(word in text for word in WARM):
        return "لطيف"
    if any(word in text for word in PERSONAL):
        return "سؤال شخصي"
    return None


def block(state) -> str:
    """One short line of state for the prompt. Empty when nothing is worth saying."""
    parts: list[str] = []
    if state.tension >= 0.4:
        parts.append("فيه شدّة في الكلام، اهدى ومتجادلش")
    if state.valence <= 0.35:
        parts.append("مزاجه واطي، خفّف الكلام وطبطب عليه")
    if state.closeness >= 0.6:
        parts.append("بينكم عِشرة، اتكلم معاه على راحتك")
    return "؛ ".join(parts)

# ------------------------------------------------------------- state store

import logging

from sqlalchemy import text


logger = logging.getLogger(__name__)

_LOAD = text(
    "SELECT valence, energy, closeness, tension, trust, updated_at "
    "FROM public.kemet_companion_state WHERE person_key = :person_key"
)
_UPSERT = text(
    "INSERT INTO public.kemet_companion_state "
    "(person_key, owner_id, valence, energy, closeness, tension, trust, updated_at) "
    "VALUES (:person_key, :owner_id, :valence, :energy, :closeness, :tension, :trust, now()) "
    "ON CONFLICT (person_key) DO UPDATE SET "
    "valence = excluded.valence, energy = excluded.energy, "
    "closeness = excluded.closeness, tension = excluded.tension, "
    "trust = excluded.trust, updated_at = now()"
)
_EVENT = text(
    "INSERT INTO public.kemet_companion_events (person_key, kind, source_message_id) "
    "VALUES (:person_key, :kind, :source_message_id) "
    "ON CONFLICT DO NOTHING"
)


async def load(session, person_key: str) -> State:
    try:
        row = (await session.execute(_LOAD, {"person_key": person_key})).first()
    except Exception as exc:  # fail open: a mood is not worth a failed reply
        logger.warning("companion state read skipped: %s", type(exc).__name__)
        return State()
    if row is None:
        return State()
    return State(
        valence=float(row[0]), energy=float(row[1]), closeness=float(row[2]),
        tension=float(row[3]), trust=float(row[4]), updated_at=str(row[5]),
    )


async def record(session, *, person_key: str, owner_id, user_text: str,
                 source_message_id: str) -> None:
    """Move the mood by this turn, if this turn was something."""
    kind = detect_kind(user_text)
    if not kind:
        return
    state = await load(session, person_key)
    rel = Relationship(baseline=State(trust=state.trust))
    rel.state = state
    moved = rel.apply(kind, source_message_id=source_message_id or "unknown")
    try:
        await session.execute(_UPSERT, {
            "person_key": person_key, "owner_id": owner_id,
            "valence": moved.valence, "energy": moved.energy,
            "closeness": moved.closeness, "tension": moved.tension,
            "trust": moved.trust,
        })
        await session.execute(_EVENT, {
            "person_key": person_key, "kind": kind,
            "source_message_id": source_message_id or "unknown",
        })
        await session.commit()
    except Exception as exc:  # fail open
        logger.warning("companion state write skipped: %s", type(exc).__name__)
        try:
            await session.rollback()
        except Exception:
            pass


async def load_block(session, person_key: str) -> str:
    return mood_mod.block(await load(session, person_key))

# ----------------------------------------------------------------- entry

def apply(reply: str, *, inbound_text: str = "", person_key: str = "",
          settings: Any = None) -> str:
    """Formatting only. Off: the same string object comes back."""
    if not reply or not enabled(settings):
        return reply
    try:
        return normalize(reply)
    except Exception:  # a formatting rule must never break a reply
        return reply


def person_key_for(channel: str, peer_id: str, *, settings: Any = None) -> str:
    """The key the memory tables use.

    Off: the key the app computes today, taken from student_memory itself, so
    every existing row still matches. On: the same shape, with the channel
    inside the hash and never a username.
    """
    if not enabled(settings):
        try:
            from app import student_memory

            return student_memory.student_key(channel, peer_id)
        except Exception:
            return channel_key(channel, peer_id,
                               salt=os.environ.get("KEMET_STUDENT_KEY_SALT", ""))
    return channel_key(channel, peer_id,
                       salt=os.environ.get("KEMET_STUDENT_KEY_SALT", ""))


async def state_block(session: Any, *, person_key: str, settings: Any = None) -> str:
    """One short line of mood for the prompt, or "" when the switch is off."""
    if not enabled(settings):
        return ""
    try:
        return await load_block(session, person_key)
    except Exception:  # a mood line is never worth a failed reply
        return ""


async def observe(session: Any, *, person_key: str, owner_id: Any, user_text: str,
                  source_message_id: str = "", settings: Any = None) -> None:
    """Record what this turn was, if the switch is on. Never raises."""
    if not enabled(settings):
        return
    try:
        await record(session, person_key=person_key, owner_id=owner_id,
                     user_text=user_text, source_message_id=source_message_id)
    except Exception:  # fail open
        return
