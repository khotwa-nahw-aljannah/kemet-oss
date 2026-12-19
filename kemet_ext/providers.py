"""Provider routes with an ordered fallback chain.

Built from the design document's requirement: one route per capability
(chat, reasoning, code, vision), each route a ranked chain, and a failure is
classified before it is handled — a rate limit, timeout, refusal of the request
shape, or a rejected key switches to the next provider; an unsafe answer or a
broken tool call stops the chain.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

CAPABILITIES = ("chat", "reasoning", "code", "vision")

# Errors worth trying the next provider with.
RETRYABLE = ("rate_limit", "timeout", "unavailable", "auth", "context_overflow")
# Errors where retrying or switching would just repeat the same mistake.
# المرفوض من مزوّد واحد مالوش لازمة يوقف السلسلة: ٤٠٠ أو مفتاح غلط عند واحد
# مش معناه إن التاني هيرفض. اللي بيمنع الاستمرار: رد مش آمن، أو نداء أداة بايظ.
FATAL = ("content_policy", "invalid_tool_call")
# أخطاء بتخص المزوّد الواحد: بنكمّل للي بعده، وبنقول سبب واحد لو الكل رفض.
PER_PROVIDER = ("bad_request",)


class ProviderError(RuntimeError):
    def __init__(self, kind: str, detail: str = "") -> None:
        if kind not in RETRYABLE + FATAL + PER_PROVIDER:
            raise ValueError(f"unknown failure kind {kind}")
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind
        self.detail = detail


@dataclass(frozen=True)
class Provider:
    name: str
    capabilities: tuple[str, ...]
    daily_limit: int = 0          # 0 = unlimited for this exercise
    used: int = 0                 # لسه موجودة للتوافق؛ العدّاد الحقيقي في Router

    def serves(self, capability: str) -> bool:
        return capability in self.capabilities

    def has_room(self) -> bool:
        return self.daily_limit == 0 or self.used < self.daily_limit


@dataclass
class Route:
    capability: str
    chain: list[Provider] = field(default_factory=list)
    calls: list = field(default_factory=list)   # آخر ٢٠٠ نداء بس

    def add(self, provider: Provider) -> None:
        if not provider.serves(self.capability):
            raise ValueError(f"{provider.name} does not serve {self.capability}")
        self.chain.append(provider)

    def _record(self, provider: str, outcome: str) -> None:
        self.calls.append((provider, outcome))
        if len(self.calls) > 200:
            del self.calls[:len(self.calls) - 200]

    def run(self, call) -> tuple[str, object]:
        """Try the chain in order. ``call(provider)`` performs the request."""
        last: ProviderError | None = None
        for provider in self.chain:
            if not provider.has_room():
                self._record(provider.name, "limit_reached")
                last = ProviderError("rate_limit", "daily limit reached")
                continue
            try:
                result = call(provider)
            except ProviderError as exc:
                self._record(provider.name, exc.kind)
                if exc.kind in FATAL:
                    raise
                last = exc
                continue
            except Exception as exc:  # noqa: BLE001 — مزوّد وقع: الباقي بيكمّل
                self._record(provider.name, "unavailable")
                last = ProviderError("unavailable", type(exc).__name__)
                continue
            self._record(provider.name, "ok")
            return provider.name, result
        raise last or ProviderError("unavailable", "no provider in the chain")


class Registry:
    """Holds one route per capability and answers 'who serves this?'."""

    def __init__(self) -> None:
        self.routes: dict[str, Route] = {cap: Route(cap) for cap in CAPABILITIES}

    def register(self, provider: Provider) -> None:
        for capability in provider.capabilities:
            if capability not in CAPABILITIES:
                raise ValueError(f"unknown capability {capability}")
            self.routes[capability].add(provider)

    def route(self, capability: str) -> Route:
        if capability not in self.routes:
            raise KeyError(f"no route for {capability}")
        return self.routes[capability]

    def providers_for(self, capability: str) -> list[str]:
        return [p.name for p in self.route(capability).chain]
