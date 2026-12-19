"""Relationship state: a few dimensions that move, then drift back.

From the design document: mood is multi-dimensional, it changes from what
happened rather than at random, and the relationship has a history. Two rules
are enforced in code: every change names the message that caused it, and a mood
swing can never move trust or authority upward.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone

DIMENSIONS = ("valence", "energy", "closeness", "tension")

# How much each kind of moment moves each dimension.
EFFECTS = {
    "لطيف": {"valence": 0.10, "energy": 0.06, "closeness": 0.05, "tension": -0.08},
    "مساعدة": {"valence": 0.08, "energy": 0.04, "closeness": 0.07, "tension": -0.04},
    "سؤال شخصي": {"valence": 0.05, "energy": 0.02, "closeness": 0.09, "tension": 0.0},
    "خناق": {"valence": -0.15, "energy": 0.05, "closeness": -0.06, "tension": 0.20},
    "اعتذار": {"valence": 0.06, "energy": 0.0, "closeness": 0.04, "tension": -0.15},
    "تجاهل": {"valence": -0.06, "energy": -0.04, "closeness": -0.05, "tension": 0.08},
}


def _clamp(v: float) -> float:
    return round(max(0.0, min(1.0, v)), 4)


@dataclass(frozen=True)
class State:
    valence: float = 0.6
    energy: float = 0.5
    closeness: float = 0.3
    tension: float = 0.1
    trust: float = 0.5
    updated_at: str = ""

    def as_dict(self) -> dict:
        return {d: getattr(self, d) for d in DIMENSIONS + ("trust",)}


class Relationship:
    def __init__(self, *, baseline: State | None = None, half_life_hours: float = 6.0) -> None:
        self.baseline = baseline or State()
        self.state = replace(self.baseline, updated_at=_now())
        self.half_life_hours = half_life_hours
        self.milestones: list[tuple[str, str, str]] = []  # (kind, at, source_message_id)

    def drift(self, *, now: str | None = None) -> State:
        """Mood comes back to the baseline; closeness and trust stay where they are."""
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
        self.state = replace(self.state, **{k: _clamp(v) for k, v in moved.items()},
                             updated_at=moment.isoformat(timespec="seconds"))
        return self.state

    def apply(self, kind: str, *, source_message_id: str, now: str | None = None) -> State:
        if kind not in EFFECTS:
            raise ValueError(f"نوع مش معروف: {kind}")
        if not (source_message_id or "").strip():
            raise ValueError("أي تغيير في الحالة لازم يكون له رسالة سبّبته")
        self.drift(now=now)
        effect = EFFECTS[kind]
        moved = {d: _clamp(getattr(self.state, d) + effect.get(d, 0.0)) for d in DIMENSIONS}
        # Mood may lower nothing and raise nothing in trust: trust is not a mood.
        self.state = replace(self.state, **moved, updated_at=self.state.updated_at)
        if (kind, source_message_id) not in [(k, s) for k, _, s in self.milestones]:
            self.milestones.append((kind, self.state.updated_at, source_message_id))
        return self.state

    def history(self, *, limit: int = 20) -> list[tuple[str, str]]:
        return [(k, at) for k, at, _ in self.milestones[-limit:]]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _parse(text: str) -> datetime:
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)
