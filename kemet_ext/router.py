"""One router over every free provider, with a ledger of who answered.

The catalog is data: name, what it can do, whether the free tier is documented,
and the page that says so. The router keeps the order, skips a provider that is
over its daily cap, switches on the failures that are worth switching for, and
records every call so «مين رد ومين فشل» is a lookup, not a guess.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

from .providers import FATAL, ProviderError


@dataclass(frozen=True)
class ProviderInfo:
    name: str
    capabilities: tuple[str, ...]
    free_tier: bool
    source_url: str
    daily_limit: int = 0          # 0 = no local cap


# Free tiers change without notice, so each line carries the page that states
# it, and only a provider whose page actually said "free" when it was fetched
# goes in the router. The rest wait in PENDING with the reason.
CATALOG: tuple[ProviderInfo, ...] = (
    ProviderInfo("gemini", ("chat", "reasoning", "vision", "code"), True,
                 "https://ai.google.dev/gemini-api/docs/pricing"),
    ProviderInfo("openrouter-free", ("chat", "reasoning", "code"), True,
                 "https://openrouter.ai/docs/api-reference/limits"),
    ProviderInfo("mistral-free", ("chat",), True, "https://mistral.ai/pricing"),
)

# Fetched 2026-12-13 06:12 and the page did not state a free tier: they are not
# in the router until someone reads a page that does.
PENDING: tuple[tuple[str, str], ...] = (
    ("groq", "https://groq.com/pricing"),
    ("cerebras", "https://www.cerebras.ai/pricing"),
    ("cloudflare-workers-ai", "https://developers.cloudflare.com/workers-ai/platform/pricing/"),
    ("huggingface-inference", "https://huggingface.co/docs/api-inference/pricing"),
)


@dataclass
class Ledger:
    ok: int = 0
    fail: int = 0
    kinds: dict[str, int] = field(default_factory=dict)
    last_error: str = ""

    def record(self, kind: str) -> None:
        if kind == "ok":
            self.ok += 1
            return
        self.fail += 1
        self.kinds[kind] = self.kinds.get(kind, 0) + 1
        self.last_error = kind


class Router:
    def __init__(self, catalog: tuple[ProviderInfo, ...] = CATALOG) -> None:
        self.catalog = catalog
        self.ledger: dict[str, Ledger] = {}
        self.used: dict[str, int] = {}
        self._lock = threading.RLock()     # عدّاد الاستخدام والسجل بيتكتبوا من خيوط

    def providers_for(self, capability: str) -> list[ProviderInfo]:
        return [p for p in self.catalog if capability in p.capabilities]

    def has_room(self, info: ProviderInfo) -> bool:
        """السقف اليومي لمزوّد — دالة عامة، مش عضو خاص."""
        with self._lock:
            return info.daily_limit == 0 or self.used.get(info.name, 0) < info.daily_limit

    _room = has_room          # الاسم القديم بيفضل شغال

    def reset_day(self) -> None:
        """السقف اليومي بيتصفّر كل يوم — وإلا المزوّد بيتقفل للأبد."""
        with self._lock:
            self.used.clear()

    def call(self, capability: str, work) -> tuple[str, object]:
        """Try the free providers in order. ``work(info)`` does the request."""
        available = [p for p in self.providers_for(capability) if self._room(p)]
        if not available:
            raise ProviderError("unavailable", f"مفيش مزوّد مجاني لـ{capability}")
        last: ProviderError | None = None
        kinds: list[str] = []
        for info in available:
            with self._lock:
                ledger = self.ledger.setdefault(info.name, Ledger())
            try:
                result = work(info)
            except ProviderError as exc:
                with self._lock:
                    ledger.record(exc.kind)
                kinds.append(exc.kind)
                if exc.kind in FATAL:
                    raise
                last = exc
                continue
            except Exception as exc:  # noqa: BLE001 — مزوّد وقع: الباقي بيكمّل
                with self._lock:
                    ledger.record("unavailable")
                kinds.append("unavailable")
                last = ProviderError("unavailable", type(exc).__name__)
                continue
            with self._lock:
                ledger.record("ok")
                self.used[info.name] = self.used.get(info.name, 0) + 1
            return info.name, result
        if kinds and all(kind == "auth" for kind in kinds):
            raise ProviderError("auth", "كل المفاتيح مرفوضة — المشكلة في الإعداد مش في الشبكة")
        if kinds and all(kind == "bad_request" for kind in kinds):
            raise ProviderError("bad_request", "كل المزوّدين رفضوا شكل الطلب نفسه")
        raise last or ProviderError("unavailable", "كل المزوّدين المجانيين فشلوا")

    def stats(self) -> list[dict[str, object]]:
        """Who answered, who failed, and with what — best first."""
        rows = []
        with self._lock:
            snapshot = list(self.ledger.items())
        for name, led in snapshot:
            total = led.ok + led.fail
            rows.append({
                "provider": name,
                "ok": led.ok,
                "fail": led.fail,
                "share": round(led.ok / total, 3) if total else 0.0,
                "last_error": led.last_error,
            })
        return sorted(rows, key=lambda r: (-float(r["share"]), -int(r["ok"])))


# موديلات عربية مفتوحة: مفيش ادعاء إنها متاحة — الموديل محتاج مستضيف.
ARABIC_MODELS: tuple[tuple[str, str, bool], ...] = (
    ("jais", "موديل عربي مفتوح من Inception، محتاج استضافة أو مزوّد بيقدّمه", True),
    ("gemini", "مزوّد مجاني موثّق، بيرد عربي كويس", False),
    ("openrouter-free", "بوابة لموديلات مجانية، بتشتغل كاحتياطي", False),
    ("mistral-free", "مزوّد مجاني موثّق، احتياطي تالت", False),
)


def arabic_chain(hosted: tuple[str, ...] = ()) -> list[str]:
    """ترتيب الرد العربي: العربي الأول لو مستضاف، وبعده المجاني الموثّق.

    ``hosted`` أسماء الموديلات/المزوّدين اللي عندك استضافة فعلية لهم.
    """
    chain: list[str] = []
    for name, _note, host_required in ARABIC_MODELS:
        if host_required and name not in hosted:
            continue
        chain.append(name)
    return chain


def arabic_notes() -> dict[str, str]:
    return {name: note for name, note, _ in ARABIC_MODELS}
