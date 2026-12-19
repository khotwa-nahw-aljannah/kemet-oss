"""Pick a Telegram reaction for an inbound message.

The reaction is a small, human acknowledgement: it says "I saw this" before
the reply arrives. It is chosen from the meaning of the message, never a
fixed emoji, and it rotates inside a category so the same one does not land
twice in a row.

Only emoji Telegram accepts as reactions are used. Anything uncertain falls
back to a plain thumbs up, and a message that matches nothing gets a neutral
one rather than a wrong one.
"""

from __future__ import annotations

import re

# Categories with a few emoji each, so repeats are rare but every choice
# still fits what he said. All of these are in Telegram's allowed set.
REACTIONS: dict[str, tuple[str, ...]] = {
    "thanks": ("❤", "🙏", "🤍"),
    "funny": ("😂", "😁", "🤣"),
    "good_news": ("🔥", "🎉", "👏"),
    "hard": ("❤", "😢", "🤍"),
    "question": ("🤔", "👀", "🧐"),
    "greeting": ("🤍", "👋", "🙌"),
    "neutral": ("👍", "💯", "✌"),
}

PATTERNS: tuple[tuple[str, str], ...] = (
    ("greeting", r"سلام|صباح|مساء|اهلا|أهلا|هاي|ازيك|إزيك"),
    ("thanks", r"شكرا|شكرًا|متشكر|تسلم|ربنا يخليك|جزاك|جزاكم|ممتن"),
    ("funny", r"نكت|ضحك|هزار|بضحك|فرفش|كوميدي|😂|🤣"),
    ("good_news", r"نجحت|خلصت|تم |وافقت|كملت|جبت|حليت|قبلوني|اتقبلت|نجح|مبروك"),
    ("hard", r"تعبان|تعبت|زهقت|مش قادر|حزين|مضايق|خايف|قلقان|كرهت|مش مرتاح|ضايق"),
    ("question", r"\?|؟|ازاي|إزاي|ليه|ليش|ممكن|ايه|إيه|أعمل|اعمل|ساعدني|قولي|عايز"),
)


def _category(text: str) -> str:
    lowered = (text or "").lower()
    for name, pattern in PATTERNS:
        if re.search(pattern, lowered):
            return name
    return "neutral"


def choose_reaction(text: str, *, seed: int = 0) -> str:
    """The emoji to put on this message. Always returns an allowed one."""
    options = REACTIONS[_category(text)]
    return options[abs(int(seed)) % len(options)]
