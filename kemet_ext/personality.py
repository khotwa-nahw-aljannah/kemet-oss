"""Fixed identity plus a mood that moves and decays.

From the design document: the personality file never rewrites itself, the mood
is four dimensions that react to context and drift back to a baseline, and the
character can change tone but can never raise a permission tier.
"""
from __future__ import annotations

from dataclasses import dataclass, field

DIMENSIONS = ("energy", "warmth", "focus", "playfulness")
PERMISSION_TIERS = ("read", "routine", "sensitive")


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


@dataclass
class Mood:
    baseline: float = 0.5
    values: dict[str, float] = field(default_factory=lambda: {d: 0.5 for d in DIMENSIONS})
    decay: float = 0.25

    def nudge(self, **deltas: float) -> dict[str, float]:
        for dim, delta in deltas.items():
            if dim not in DIMENSIONS:
                raise ValueError(f"unknown mood dimension {dim}")
            self.values[dim] = _clamp(self.values[dim] + delta)
        return dict(self.values)

    def tick(self, steps: int = 1) -> dict[str, float]:
        """Let the mood drift back toward the baseline."""
        if steps < 0:
            raise ValueError("steps cannot be negative")
        for _ in range(steps):
            for dim in DIMENSIONS:
                current = self.values[dim]
                self.values[dim] = _clamp(current + (self.baseline - current) * self.decay)
        return dict(self.values)

    def label(self) -> str:
        e, w, f, p = (self.values[d] for d in ("energy", "warmth", "focus", "playfulness"))
        if f >= 0.65:
            return "مركّز"
        if p >= 0.65 and e >= 0.5:
            return "هادي وبهزار"
        if w >= 0.65:
            return "دافي"
        if e <= 0.35:
            return "هادي"
        return "عادي"

    def expression(self) -> str:
        """A visual/voice tag the surface can use; never a claim of feeling."""
        return f"mood:{self.label()}"


@dataclass(frozen=True)
class Identity:
    """The parts that must not change with the mood or the provider."""
    name: str
    voice: tuple[str, ...]
    boundaries: tuple[str, ...]
    max_tier: str = "routine"

    def __post_init__(self) -> None:
        if self.max_tier not in PERMISSION_TIERS:
            raise ValueError(f"unknown permission tier {self.max_tier}")


class Character:
    """Identity + mood, with the permission ceiling enforced in code."""

    def __init__(self, identity: Identity, mood: Mood | None = None) -> None:
        self.identity = identity
        self.mood = mood or Mood()

    def react(self, *, sentiment: str) -> dict:
        if sentiment == "praise":
            self.mood.nudge(warmth=0.15, playfulness=0.1)
        elif sentiment == "criticism":
            self.mood.nudge(focus=0.15, playfulness=-0.1)
        elif sentiment == "urgent":
            self.mood.nudge(focus=0.2, energy=0.1)
        elif sentiment == "smalltalk":
            self.mood.nudge(playfulness=0.15, energy=0.05)
        else:
            raise ValueError(f"unknown sentiment {sentiment}")
        return {"mood": dict(self.mood.values), "label": self.mood.label(),
                "expression": self.mood.expression()}

    def allow(self, tier: str) -> bool:
        """Mood can never widen permission; only the identity ceiling decides."""
        if tier not in PERMISSION_TIERS:
            raise ValueError(f"unknown permission tier {tier}")
        return PERMISSION_TIERS.index(tier) <= PERMISSION_TIERS.index(self.identity.max_tier)
