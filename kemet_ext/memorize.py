"""التسميع والحفظ: مقارنة النص المسموع بالمحفوظ، موضع السقوط، وتكرار متباعد.

كله محلي ومن غير شبكة، فالتسميع شغال والنت مقطوع. الصوت نفسه مش بيطلع من
الجهاز؛ اللي بيوصل هنا نص.
"""
from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

DIACRITICS = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")
PUNCT = re.compile(r"[^\w\s\u0621-\u064A]")


def words(text: str) -> list[str]:
    body = DIACRITICS.sub("", text or "")
    body = PUNCT.sub(" ", body)
    return [w for w in body.split() if w]


def compare(target: str, recited: str) -> dict:
    """مقارنة كلمة بكلمة: وصل لفين، وأول موضع سقوط، ونسبة الدقة."""
    want, got = words(target), words(recited)
    if not want:
        return {"ok": False, "note": "مفيش نص أصلي أقارن بيه", "drop_at": 0,
                "matched": 0, "total": 0, "accuracy": 0.0, "missing": []}
    matched = 0
    for index, word in enumerate(got):
        if index < len(want) and word == want[index]:
            matched += 1
        else:
            break
    drop_at = matched + 1 if matched < len(want) else 0
    accuracy = round(100 * matched / len(want), 1)
    return {"ok": drop_at == 0, "drop_at": drop_at, "matched": matched,
            "total": len(want), "accuracy": accuracy,
            "missing": want[matched:][:10],
            "note": "كمل للآخر" if drop_at == 0 else f"وقفت عند الكلمة رقم {drop_at}"}


def cue(target: str, *, keep: int = 2) -> str:
    """تسميع من غير رؤية النص: أول كلمات بس."""
    tokens = words(target)
    if not tokens:
        return ""
    head = " ".join(tokens[:keep])
    return f"{head} … (كمل من غير ما تبص على النص)"


def segments(target: str, *, size: int = 6) -> list[str]:
    tokens = words(target)
    return [" ".join(tokens[i:i + size]) for i in range(0, len(tokens), size)]


def pick_segment(parts: list[str], *, seed: int | None = None) -> str:
    """تسميع عشوائي: من مكان مختلف كل مرة."""
    if not parts:
        return ""
    rng = random.Random(seed)
    return rng.choice(parts)


@dataclass
class Segment:
    text: str
    attempts: int = 0
    strength: float = 0.3          # 0..1
    last_at: str = ""

    @property
    def id(self) -> str:
        return self.text[:24]


@dataclass
class Memorized:
    segments: list[Segment] = field(default_factory=list)

    def add(self, text: str) -> Segment:
        segment = Segment(text=text)
        self.segments.append(segment)
        return segment

    def record(self, segment_id: str, *, accuracy: float,
               now: datetime | None = None) -> Segment | None:
        now = now or datetime.now(timezone.utc)
        for segment in self.segments:
            if segment.id == segment_id:
                segment.attempts += 1
                delta = (accuracy / 100.0 - 0.6) * 0.4
                segment.strength = max(0.05, min(0.99, segment.strength + delta))
                segment.last_at = now.isoformat(timespec="seconds")
                return segment
        return None

    def done(self) -> list[Segment]:
        """المقطع بيتحسب محفوظ بعد قوة ٠٫٧٥ — يعني تسميع صح متكرر."""
        return [s for s in self.segments if s.strength >= 0.75]


def interval_days(strength: float, *, ease: float = 2.3) -> float:
    """فاصل المراجعة: أقوى حفظًا = أطول."""
    strength = max(0.05, min(0.99, strength))
    return round(max(0.5, ease * math.exp(3.0 * strength) / math.e), 1)


def next_review(segment: Segment, now: datetime | None = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    return now + timedelta(days=interval_days(segment.strength))


def retention(segment: Segment, now: datetime | None = None) -> float:
    """تقدير نسبة التذكّر دلوقتي (منحنى نسيان بسيط)."""
    if not segment.last_at:
        return round(segment.strength, 2)
    now = now or datetime.now(timezone.utc)
    try:
        last = datetime.fromisoformat(segment.last_at)
    except ValueError:
        return round(segment.strength, 2)
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    days = max(0.0, (now - last).total_seconds() / 86400)
    decay = math.exp(-days / max(0.5, interval_days(segment.strength)))
    return round(max(0.0, min(1.0, segment.strength * decay)), 2)


def due_for_review(book: Memorized, *, threshold: float = 0.9,
                   now: datetime | None = None) -> list[Segment]:
    """مراجعة قبل النسيان: اللي تذكّره متوقع ينزل تحت الحد."""
    return [s for s in book.segments if retention(s, now) < threshold]


def offline_ready() -> dict:
    return {"works_offline": True,
            "why": "كل الحسابات هنا محلية، والتسميع محتاج نص بس.",
            "audio": "الصوت بيتحوّل على الجهاز؛ مفيش رفع."}


def limits() -> dict[str, str]:
    return {
        "audio": "المقارنة على النص، مش على الصوت؛ تحويل الصوت بيحصل على الجهاز.",
        "estimate": "نسبة التذكّر تقدير رياضي، مش قياس للحفظ الحقيقي.",
        "offline": "التسميع شغال من غير إنترنت.",
    }
