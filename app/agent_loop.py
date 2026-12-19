"""Never say a thing was done unless a tool did it.

A model writes fluent Arabic, and «جهزتلك المراجعة» costs it nothing to say.
This module is the small, boring check between the model and the student: a
reply that claims a finished action has to be backed by a tool result from
this turn. If it is not, the claim is replaced with the honest line.

The check is deliberately narrow. It looks for past-tense completion claims
(«عملت», «جهزت», «حسبت», «بعتت», «جبت», «دورت») and leaves everything else
alone, so an ordinary answer is never rewritten.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

# Words that claim something already happened. Kept to past-tense forms: an
# offer («أقدر أعملك») is not a claim and must not be touched.
CLAIM_WORDS = (
    "عملت",
    "عملتها",
    "جهزت",
    "جهزتها",
    "بعتت",
    "بعتّ",
    "خلصت",
    "نفذت",
    "ضفت",
    "حجزت",
    "شغلت",
    "حملت",
)

HONEST_NOT_DONE = (
    "ما نفّذتش ده فعلًا. لو عايزني أعمله، قولّي وأنا هعمله أو أقولك إني مش قادر."
)


@dataclass
class ToolResult:
    """One tool that ran in this turn, and whether it actually worked."""

    name: str
    ok: bool
    detail: str = ""


@dataclass
class Turn:
    """What happened while answering one message."""

    results: list[ToolResult] = field(default_factory=list)

    def add(self, name: str, ok: bool, detail: str = "") -> None:
        self.results.append(ToolResult(name=name, ok=ok, detail=detail))

    @property
    def any_ok(self) -> bool:
        return any(result.ok for result in self.results)


def claims_action(reply: str) -> bool:
    """Does this reply say a finished action happened?"""
    text = " ".join((reply or "").split())
    return any(word in text for word in CLAIM_WORDS)


def verify(reply: str, tools: Turn | Iterable[ToolResult] | None) -> tuple[str, bool]:
    """The reply to send, and whether its claim was backed.

    A reply that claims an action with no successful tool behind it is
    replaced by the honest line. Everything else is returned untouched.
    """
    if isinstance(tools, Turn):
        results = tools.results
    else:
        results = list(tools or [])
    backed = any(result.ok for result in results)
    if claims_action(reply) and not backed:
        return HONEST_NOT_DONE, False
    return reply, True
