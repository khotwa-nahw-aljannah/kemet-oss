"""الأوفلاين والنت الضعيف: كاش بأعمار، وضع بيانات محدودة، واجهة خفيفة، ومؤشر انتظار.

الهدف: التجربة تفضل محتملة على شبكة وحشة، والطالب يعرف إيه اللي بيحصل بدل
ما يقعد يبص على شاشة ساكتة.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

# عمر الكاش لكل نوع بيانات: الأسعار بتتغير أسرع من الدروس.
TTL_SECONDS = {
    "curriculum": 60 * 60 * 24 * 30,
    "lesson": 60 * 60 * 24 * 7,
    "definition": 60 * 60 * 24 * 30,
    "price": 60 * 60 * 6,
    "news": 60 * 30,
    "search": 60 * 15,
}


@dataclass
class Entry:
    key: str
    value: str
    kind: str
    stored_at: float = field(default_factory=time.time)

    def age(self, now: float | None = None) -> float:
        return max(0.0, (now or time.time()) - self.stored_at)

    def fresh(self, now: float | None = None) -> bool:
        return self.age(now) <= TTL_SECONDS.get(self.kind, 3600)


class Cache:
    def __init__(self) -> None:
        self.entries: dict[str, Entry] = {}

    def put(self, key: str, value: str, kind: str = "lesson") -> Entry:
        entry = Entry(key=key, value=value, kind=kind)
        self.entries[key] = entry
        return entry

    def get(self, key: str, *, now: float | None = None) -> str | None:
        entry = self.entries.get(key)
        if entry is None or not entry.fresh(now):
            return None
        return entry.value

    def stale(self, *, now: float | None = None) -> list[Entry]:
        return [e for e in self.entries.values() if not e.fresh(now)]

    def size(self) -> int:
        return len(self.entries)


@dataclass(frozen=True)
class Profile:
    name: str
    save_data: bool = False
    reduce_effects: bool = False
    autoplay_media: bool = True
    max_media_kb: int = 0            # 0 = مفيش حد

    @classmethod
    def weak_network(cls) -> "Profile":
        return cls(name="weak", save_data=True, reduce_effects=True,
                   autoplay_media=False, max_media_kb=200)

    @classmethod
    def weak_phone(cls) -> "Profile":
        return cls(name="lite", reduce_effects=True, autoplay_media=False)


def should_download(profile: Profile, size_kb: int) -> bool:
    if not profile.autoplay_media:
        return False
    if profile.max_media_kb and size_kb > profile.max_media_kb:
        return False
    return True


def answer_offline(question: str, cache: Cache, *, now: float | None = None) -> dict:
    """لو النت مقطوع: نجاوب من الكاش ونقول إنه كاش."""
    hit = cache.get(question, now=now)
    if hit is None:
        return {"answered": False, "text": "",
                "note": "مفيش نت ومفيش نسخة محفوظة للسؤال ده"}
    return {"answered": True, "text": hit, "from_cache": True,
            "note": "من نسخة محفوظة على جهازك"}


class Stopwatch:
    """مؤشر انتظار: بيقيس أول رد وبيقوله."""

    def __init__(self) -> None:
        self.started = time.monotonic()
        self.first: float | None = None
        self.finished: float | None = None

    def mark_first(self) -> float:
        self.first = time.monotonic() - self.started
        return self.first

    def finish(self) -> float:
        self.finished = time.monotonic() - self.started
        return self.finished

    def line(self) -> str:
        if self.first is None:
            return "لسه مفيش رد"
        if self.finished is None:
            return f"بدأت أرد بعد {self.first:.1f} ثانية"
        return f"أول رد {self.first:.1f} ثانية، وخلصت في {self.finished:.1f}"


class FakeNetwork:
    """محاكاة شبكة بطيئة أو مقطوعة، للاختبار."""

    def __init__(self, *, latency: float = 0.0, fail: bool = False,
                 drop_after: int | None = None) -> None:
        self.latency = latency
        self.fail = fail
        self.drop_after = drop_after
        self.calls = 0

    def call(self, fn, *args, **kwargs):
        self.calls += 1
        if self.fail:
            raise ConnectionError("الشبكة مقطوعة")
        if self.drop_after is not None and self.calls > self.drop_after:
            raise ConnectionError("الشبكة قطعت في النص")
        if self.latency:
            time.sleep(min(self.latency, 0.01))
        return fn(*args, **kwargs)


def limits() -> dict[str, str]:
    return {
        "cache": "الكاش بيقلل الطلبات، ومش بيخزن بيانات شخصية على السيرفر.",
        "offline": "الأوفلاين بيجاوب من اللي محفوظ على جهازه بس، وبيقول إنه من الكاش.",
        "media": "في وضع البيانات المحدودة الوسائط مش بتتحمّل تلقائيًا.",
    }
