"""تصنيف المهمة قبل ما تبدأ: محتاجة الجهاز، ولا بتشتغل على السيرفر.

القاعدة اللي بتحمي المستخدم: أي مهمة بتلمس جهازه (ماوس، ملفات، برامج) مش
بتتنفذ وهو مقفول — بتستنى في الطابور وتقول له إنها اتأخرت. وأي مهمة سيرفر
ممنوع تقرا بيانات شخصية من جهازه.
"""
from __future__ import annotations

from dataclasses import dataclass

DEVICE_WORDS = (
    "ماوس", "اضغط", "افتح البرنامج", "الشاشة", "سطح المكتب", "ملف على جهازي",
    "نزّل على جهازي", "الطابعة", "الكيبورد", "pyautogui",
    "click", "mouse", "desktop", "local file", "install on my pc",
)

SERVER_WORDS = (
    "ابحث", "بحث", "ويب", "لخّص", "اكتب لي", "ولّد ملف", "حمّل", "نزّل من",
    "احسب", "حوّل", "ترجم", "search", "summarize", "download", "generate",
)

PERSONAL_MARKERS = ("ملفاتي", "صورتي", "محادثاتي", "بياناتي", "جهات اتصالي",
                    "my files", "my photos", "my messages")


@dataclass(frozen=True)
class TaskKind:
    kind: str                 # device | server
    needs_device: bool
    reason: str
    blocks_on_locked_device: bool
    may_read_personal_data: bool

    def announce(self) -> str:
        """اللي بيتقال لصاحب الحساب قبل ما المهمة تبدأ."""
        if self.needs_device:
            return ("المهمة دي محتاجة جهازك — لو الجهاز مقفول هتستنى في الطابور "
                    "وتتنفّذ أول ما يفتح، وهقولك إنها اتأخرت.")
        return "المهمة دي بتتنفّذ على السيرفر، فمش محتاجة جهازك يكون مفتوح."


def classify(text: str) -> TaskKind:
    body = (text or "").lower()
    device_hits = sum(1 for w in DEVICE_WORDS if w in body)
    server_hits = sum(1 for w in SERVER_WORDS if w in body)
    personal = any(marker in body for marker in PERSONAL_MARKERS)

    if device_hits and device_hits >= server_hits:
        return TaskKind("device", True,
                        f"فيها {device_hits} إشارة لجهازك",
                        blocks_on_locked_device=True,
                        may_read_personal_data=personal)
    if server_hits:
        return TaskKind("server", False,
                        f"فيها {server_hits} إشارة لشغل سيرفر",
                        blocks_on_locked_device=False,
                        may_read_personal_data=False)
    return TaskKind("device", True, "مفيش إشارة واضحة، فبنفترض إنها محتاجة الجهاز",
                    blocks_on_locked_device=True,
                    may_read_personal_data=personal)


def server_allowed(text: str) -> tuple[bool, str]:
    """السيرفر ممنوع يقرا بيانات شخصية من الجهاز."""
    kind = classify(text)
    if kind.needs_device:
        return False, "محتاجة جهازك"
    if any(marker in (text or "").lower() for marker in PERSONAL_MARKERS):
        return False, "بتقرا بيانات شخصية — مش هتتنفّذ على السيرفر"
    return True, "شغل سيرفر عادي"


@dataclass
class Queued:
    """مهمة مستنية الجهاز يفتح."""
    text: str
    due_at: str = ""
    reason: str = "الجهاز كان مقفول"

    def late_note(self) -> str:
        return f"المهمة دي اتأخرت: {self.reason}. هبدأ فيها دلوقتي."
