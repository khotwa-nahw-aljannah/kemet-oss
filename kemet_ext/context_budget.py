"""Context assembly under a token ceiling.

Order comes from the design document: guidance, preferences, retrieved memory,
environment, dialogue window, tool definitions. The current turn is never
dropped; when the budget runs out the oldest dialogue goes first.
"""
from __future__ import annotations

from dataclasses import dataclass, field

PRIORITY = ("guidance", "preferences", "memory", "environment", "dialogue", "tools")


def _cut_words(text: str, limit: int) -> str:
    """القص على آخر مسافة قبل الحد: مش بنقطع كلمة ولا حرف مركّب في نصه."""
    body = text or ""
    if limit >= len(body):
        return body.rstrip()
    window = body[:max(0, limit)]
    cut = window.rfind(" ")
    if cut <= 0:
        cut = window.rfind("\n")
    if cut <= 0:
        return window.rstrip()          # نص من غير مسافات: مفيش حل أحسن
    return window[:cut].rstrip()


def tokens(text: str) -> int:
    """تقدير متحفظ: العربي بياخد توكنز أكتر من عدد الكلمات، فبنحسب بالحروف."""
    body = text or ""
    if not body:
        return 1
    return max(1, round(len(body) / 2.5))


@dataclass
class ContextBuilder:
    ceiling: int
    sections: dict[str, list[str]] = field(default_factory=dict)

    def add(self, section: str, text: str) -> None:
        if section not in PRIORITY:
            raise ValueError(f"unknown section {section}")
        self.sections.setdefault(section, []).append(text)

    def build(self, *, current_turn: str) -> dict:
        if not (current_turn or "").strip():
            raise ValueError("a turn cannot be empty")
        # التوجيه بياخد مكانه الأول: أول رسالة طويلة مش هتشيل قواعد الصدق.
        guidance = list(self.sections.get("guidance", []))
        guidance_cost = sum(tokens(item) for item in guidance)
        turn_cost = tokens(current_turn)
        truncated = False
        if guidance_cost + turn_cost > self.ceiling:
            room = max(0, self.ceiling - guidance_cost)
            current_turn = _cut_words(current_turn, int(room * 2.5))
            if not current_turn:
                raise ValueError("التوجيه لوحده مالّي الميزانية — لازم يتقصّر")
            truncated = True
            turn_cost = tokens(current_turn)

        budget = self.ceiling - turn_cost - guidance_cost
        kept: list[str] = list(guidance)
        used = guidance_cost
        dropped: list[str] = []

        stopped = False
        for section in PRIORITY:
            if section == "guidance":
                continue
            if stopped:
                if section not in dropped:
                    dropped.append(section)
                continue
            items = list(self.sections.get(section, []))
            if section == "dialogue":
                chosen: list[str] = []
                for text in reversed(items):
                    cost = tokens(text)
                    if used + cost <= budget:
                        chosen.append(text)
                        used += cost
                    else:
                        if section not in dropped:
                            dropped.append(section)
                        stopped = True
                        break
                kept.extend(reversed(chosen))
                continue
            for text in items:
                cost = tokens(text)
                if used + cost <= budget:
                    kept.append(text)
                    used += cost
                else:
                    dropped.append(section)
                    stopped = True   # قسم أهم اتقصّر: مفيش معنى نكمّل اللي تحته
                    break

        kept.append(current_turn)
        return {"text": "\n".join(kept), "used": used + turn_cost, "dropped": dropped,
                "over_ceiling": False, "truncated": truncated}
