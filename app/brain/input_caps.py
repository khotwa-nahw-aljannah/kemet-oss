"""سقف توكنز الدخل حسب الطبقة، مش رقم واحد للكل.

القاعدة: السقف = min(ميزانية الطبقة، نافذة الموديل − أقصى خروج − هامش أمان).
طبقة التصنيف/التوجيه مابتحتاجش أكتر من كام مية توكن، والشات العادي ٦٠٠٠،
والاسترجاع بياخد ١٦ ألف، والـdeep بياخد ٦٠٪ من النافذة.
"""

from __future__ import annotations

from app.brain import tokenizer

TIER_BUDGETS = {
    "classify": 800,
    "chat": 6_000,
    "retrieval": 16_000,
    "deep": None,      # بيتحسب من النافذة
}
DEEP_SHARE = 0.60
SAFETY = 0.10          # ١٠٪ من النافذة تتساب أمان
DEFAULT_WINDOW = 32_000
DEFAULT_OUTPUT = 2_000


def cap_for(tier: str, window: int | None = None,
            max_output: int | None = None) -> int:
    """أقصى توكنز دخل للطبقة دي، بحدود النافذة."""
    window = int(window or DEFAULT_WINDOW)
    max_output = int(max_output or DEFAULT_OUTPUT)
    room = window - max_output - int(window * SAFETY)
    room = max(500, room)
    budget = TIER_BUDGETS.get(tier, TIER_BUDGETS["chat"])
    if budget is None:
        return min(room, int(window * DEEP_SHARE))
    return min(int(budget), room)


def over(text: str | None, tier: str = "chat",
         window: int | None = None, max_output: int | None = None) -> bool:
    return tokenizer.estimate(text) > cap_for(tier, window, max_output)
